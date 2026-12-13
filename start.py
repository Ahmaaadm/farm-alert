#!/usr/bin/env python3
"""
Farm Alert - set up and run everything with ONE command (Windows, macOS, Linux).

    python start.py             first time: installs everything, fills the database, opens the website
                                next times: just starts the website (a few seconds)
    python start.py --rebuild   run the ML pipeline again (for example after adding new data)
    python start.py --retrain   also retrain the model (results will change slightly)

You need these installed first:
    Python 3.11 or newer      https://www.python.org/downloads/   (Windows: tick "Add python.exe to PATH")
    Node.js 20 or newer       https://nodejs.org/
    PostgreSQL 15 or newer    https://www.postgresql.org/download/ (remember the password you give
                              the "postgres" user during installation; this script asks for it once)

Press Ctrl+C to stop the website.
"""
import argparse
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
WINDOWS = os.name == "nt"
VENV_PY = VENV / ("Scripts/python.exe" if WINDOWS else "bin/python")
REQUIREMENTS = ROOT / "backend" / "requirements.txt"
INSTALLED_MARK = VENV / ".farm_alert_installed"
MODEL_FILES = [ROOT / "artifacts" / f for f in ("lgbm_model.txt", "level_cutoffs.json", "train_info.json")]
# made by the pipeline; the back end needs them to run the models live
LIVE_FILES = [ROOT / "artifacts" / f for f in ("knn_indexes.joblib", "climatology.parquet")]


def say(msg: str) -> None:
    print(f"\n==> {msg}", flush=True)


def fail(msg: str) -> None:
    print(f"\nERROR: {msg}\n", flush=True)
    sys.exit(1)


def run(cmd: list, cwd: Path = ROOT) -> None:
    """Run a command and stop the script if it fails."""
    if subprocess.call([str(c) for c in cmd], cwd=cwd) != 0:
        fail("this command failed: " + " ".join(str(c) for c in cmd))


# --------------------------------------------------------------- part 1 (any Python)
def make_env_file() -> None:
    """Create .env from .env.example and make sure SECRET_KEY has a random value."""
    env = ROOT / ".env"
    if not env.exists():
        shutil.copy(ROOT / ".env.example", env)
        say("created the settings file .env")
    lines = env.read_text(encoding="utf-8").splitlines()
    changed = False
    for i, line in enumerate(lines):
        if line.strip() == "SECRET_KEY=":
            lines[i] = "SECRET_KEY=" + secrets.token_hex(32)
            changed = True
    if changed:
        env.write_text("\n".join(lines) + "\n", encoding="utf-8")
        say("generated a random SECRET_KEY in .env")


def make_venv() -> None:
    """Create the Python environment .venv and install the packages (only when needed)."""
    if not VENV_PY.exists():
        say("creating the Python environment .venv (once)")
        if subprocess.call([sys.executable, "-m", "venv", str(VENV)]) != 0:
            fail("could not create .venv. On Ubuntu/Debian install it with: sudo apt install python3-venv")
    if not INSTALLED_MARK.exists() or INSTALLED_MARK.stat().st_mtime < REQUIREMENTS.stat().st_mtime:
        say("installing the Python packages (once, takes a few minutes)")
        run([VENV_PY, "-m", "pip", "install", "--upgrade", "pip"])
        if subprocess.call([str(VENV_PY), "-m", "pip", "install", "-r", str(REQUIREMENTS)]) != 0:
            shutil.rmtree(VENV, ignore_errors=True)   # start clean next time
            fail("installing the Python packages failed (see the messages above).\n"
                 "  Check the internet connection. If it says a package could not be built, this Python\n"
                 f"  version ({sys.version.split()[0]}) is too new for some packages: install Python 3.12\n"
                 "  from https://www.python.org/downloads/ and run start.py with it.")
        INSTALLED_MARK.write_text("ok")


# --------------------------------------------------------------- part 2 (inside .venv)
def check_database() -> None:
    """Connect to the database from .env; offer to create it if it does not exist yet."""
    from dotenv import load_dotenv
    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url

    load_dotenv(ROOT / ".env")
    url = make_url(os.environ["DATABASE_URL"])
    try:
        create_engine(url).connect().close()
        return
    except Exception as exc:                                    # noqa: BLE001
        first_error = str(exc).strip().splitlines()[0]

    say(f"cannot connect to the database '{url.database}' on {url.host}:{url.port or 5432}")
    print(f"    ({first_error})")
    print("    Is PostgreSQL installed and running? If yes, this script can create the database now.")
    admin = input("    PostgreSQL admin user name [postgres]: ").strip() or "postgres"
    import getpass
    password = getpass.getpass(f"    Password of '{admin}' (the one chosen when installing PostgreSQL): ")

    import psycopg
    from psycopg import sql
    try:
        conn = psycopg.connect(host=url.host or "localhost", port=url.port or 5432, user=admin,
                               password=password or None, dbname="postgres", autocommit=True)
    except Exception as exc:                                    # noqa: BLE001
        fail(f"could not log in as '{admin}': {str(exc).strip().splitlines()[0]}\n"
             "  Check that PostgreSQL is running and the password is right.\n"
             "  Linux alternative (then run start.py again):\n"
             f"    sudo -u postgres psql -c \"CREATE USER {url.username} WITH PASSWORD '{url.password}';\" "
             f"-c \"CREATE DATABASE {url.database} OWNER {url.username};\"")
    with conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (url.username,)).fetchone():
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(url.username), sql.Literal(url.password)))
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (url.database,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(url.database), sql.Identifier(url.username)))
    say(f"database '{url.database}' is ready")
    create_engine(url).connect().close()


def database_has_forecasts() -> bool:
    from sqlalchemy import create_engine, text
    try:
        with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
            return conn.execute(text("SELECT count(*) FROM predictions")).scalar() > 0
    except Exception:                                           # noqa: BLE001  (table missing)
        return False


def fill_database(rebuild: bool, retrain: bool) -> None:
    if not (rebuild or retrain) and database_has_forecasts() and all(f.exists() for f in LIVE_FILES):
        return
    model_ready = all(f.exists() for f in MODEL_FILES)
    if retrain or not model_ready:
        say("running the full ML pipeline with training (a few minutes)")
        run([sys.executable, "-m", "ml.run_pipeline"])
    else:
        say("running the ML pipeline with the included trained model (about 1-2 minutes)")
        run([sys.executable, "-m", "ml.run_pipeline", "--skip-train"])


def find_npm() -> str:
    npm = shutil.which("npm")
    if not npm:
        fail("Node.js (npm) was not found. Install Node.js 20+ from https://nodejs.org/ "
             "then open a NEW terminal and run start.py again.")
    return npm


def install_frontend(npm: str) -> None:
    if not (ROOT / "frontend" / "node_modules").exists():
        say("installing the website packages (once, takes a minute)")
        run([npm, "install"], cwd=ROOT / "frontend")


def free_port(start: int) -> int:
    """First port from `start` that nothing is listening on (macOS uses 5000 for AirPlay)."""
    for port in range(start, start + 20):
        try:   # something answers on localhost (IPv4 or IPv6) -> busy
            socket.create_connection(("localhost", port), timeout=0.5).close()
            continue
        except OSError:
            pass
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    fail(f"no free port near {start}")
    return start


def wait_for_port(port: int, proc: subprocess.Popen, name: str, seconds: int = 90) -> None:
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None:
            fail(f"the {name} stopped while starting (see the messages above)")
        try:
            socket.create_connection(("localhost", port), timeout=1).close()
            return
        except OSError:
            time.sleep(0.5)
    fail(f"the {name} did not start within {seconds} s")


def start_process(cmd: list, cwd: Path, env: dict) -> subprocess.Popen:
    """Start in its own process group so Ctrl+C is handled here and both servers stop cleanly."""
    extra = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS
             else {"start_new_session": True})
    return subprocess.Popen([str(c) for c in cmd], cwd=cwd, env=env, **extra)


def stop_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if WINDOWS:   # also stops the node process started by npm
        subprocess.call(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def serve(npm: str, open_browser: bool) -> None:
    api_port, web_port = free_port(5000), free_port(5180)
    env = dict(os.environ,
               CORS_ORIGIN=f"http://localhost:{web_port}",          # these win over the .env values
               VITE_API_URL=f"http://localhost:{api_port}/api")
    say(f"starting the back end on port {api_port} and the website on port {web_port}")
    api = start_process([sys.executable, "-m", "flask", "--app", "backend.wsgi", "run",
                         "--port", api_port], ROOT, env)
    web = start_process([npm, "run", "dev", "--", "--port", web_port, "--strictPort"],
                        ROOT / "frontend", env)
    try:
        wait_for_port(api_port, api, "back end")
        wait_for_port(web_port, web, "website")
        site = f"http://localhost:{web_port}"
        print("\n" + "=" * 60)
        print(f"  Farm Alert is running:  {site}")
        print("  Press Ctrl+C here to stop it.")
        print("=" * 60 + "\n", flush=True)
        if open_browser:
            webbrowser.open(site)
        while api.poll() is None and web.poll() is None:
            time.sleep(1)
        print("\nOne of the servers stopped (see the messages above).")
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # a second Ctrl+C must not interrupt the clean stop
        print("\nStopping...", flush=True)
        stop_process(web)
        stop_process(api)
        print("Stopped.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Set up and run Farm Alert")
    ap.add_argument("--rebuild", action="store_true", help="run the ML pipeline again")
    ap.add_argument("--retrain", action="store_true", help="run the pipeline and retrain the model")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    ap.add_argument("--inside-venv", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if not args.inside_venv:                       # part 1: plain Python, no packages needed
        if sys.version_info < (3, 11):
            fail(f"Python 3.11 or newer is needed (this is {sys.version.split()[0]}).")
        if sys.version_info >= (3, 15):
            say(f"note: Python {sys.version.split()[0]} is newer than the tested versions (3.12-3.14). "
                "If installing the packages fails, install Python 3.13.")
        os.chdir(ROOT)
        os.environ["PYTHONUTF8"] = "1"            # Windows: read/write every text file as UTF-8
        make_env_file()
        make_venv()
        # continue with the Python inside .venv, which has all the packages
        cmd = [str(VENV_PY), str(Path(__file__).resolve()), "--inside-venv"] + sys.argv[1:]
        child = subprocess.Popen(cmd, cwd=ROOT)
        while True:   # on Ctrl+C keep waiting: the child stops the servers itself, then exits
            try:
                sys.exit(child.wait())
            except KeyboardInterrupt:
                continue

    npm = find_npm()                               # part 2: inside .venv
    check_database()
    fill_database(args.rebuild, args.retrain)
    install_frontend(npm)
    serve(npm, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
