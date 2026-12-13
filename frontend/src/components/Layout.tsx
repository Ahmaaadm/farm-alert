// The frame around every page: the green bar at the top, the page itself, and the footer.
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import Icon from "./Icon";
import LanguageToggle from "./LanguageToggle";

// menu link style: white and bold for the page we're on
function menuLinkClass({ isActive }: { isActive: boolean }): string {
  const look = isActive ? "bg-white text-brand font-semibold shadow-sm" : "text-white/85 hover:bg-white/10 hover:text-white";
  return `inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-sm transition ${look}`;
}

export default function Layout() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const logoutAndGoHome = () => {
    logout();
    navigate("/");
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* top bar, it stays visible when you scroll */}
      <header className="sticky top-0 z-[1000] bg-gradient-to-r from-brand-dark via-brand to-brand-mid text-white shadow-lift">
        <div className="max-w-page mx-auto px-4 lg:px-8 py-3 flex flex-wrap items-center gap-x-6 gap-y-2">
          {/* logo and name, click to go back to the map */}
          <NavLink to="/" className="flex items-center gap-3 me-auto">
            <span className="grid place-items-center h-10 w-10 rounded-2xl bg-white/15 ring-1 ring-white/25">
              <Icon name="leaf" size={22} />
            </span>
            <span>
              <span className="block text-lg font-bold leading-tight">{t("app.title")}</span>
              <span className="block text-xs text-white/70">{t("app.subtitle")}</span>
            </span>
          </NavLink>

          {/* menu, "My farms" and "History" only show up after login */}
          <nav className="flex flex-wrap gap-1">
            <NavLink to="/" end className={menuLinkClass}><Icon name="map" size={16} />{t("nav.home")}</NavLink>
            <NavLink to="/check" className={menuLinkClass}><Icon name="pin" size={16} />{t("nav.check")}</NavLink>
            {user && <NavLink to="/farms" className={menuLinkClass}><Icon name="farm" size={16} />{t("nav.farms")}</NavLink>}
            {user && <NavLink to="/history" className={menuLinkClass}><Icon name="layers" size={16} />{t("nav.history")}</NavLink>}
            {user && <NavLink to="/ask" className={menuLinkClass}><Icon name="chat" size={16} />{t("nav.ask")}</NavLink>}
          </nav>

          {/* user name + log out, or log in + register, then the language button */}
          <div className="flex items-center gap-2 text-sm">
            {user ? (
              <>
                <span className="inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-3 py-2" data-testid="user-name">
                  <Icon name="user" size={16} />{user.name}
                </span>
                <button onClick={logoutAndGoHome} className="rounded-xl px-3 py-2 hover:bg-white/10">
                  {t("nav.logout")}
                </button>
              </>
            ) : (
              <>
                <NavLink to="/login" className={menuLinkClass}>{t("nav.login")}</NavLink>
                <NavLink to="/register" className="rounded-xl bg-white text-brand px-4 py-2 font-semibold hover:bg-brand-light">
                  {t("nav.register")}
                </NavLink>
              </>
            )}
            <LanguageToggle />
          </div>
        </div>
      </header>

      {/* the current page goes here (see App.tsx) */}
      <main className="flex-1 w-full max-w-page mx-auto px-4 lg:px-8 py-6">
        <Outlet />
      </main>

      <footer className="border-t border-black/5 bg-white/60">
        <div className="max-w-page mx-auto px-4 lg:px-8 py-4 flex flex-wrap items-center justify-between gap-2 text-xs text-black/55">
          <span className="inline-flex items-center gap-1.5"><Icon name="leaf" size={14} />{t("app.title")} · {t("about.disclaimer")}</span>
          <span>NASA MODIS MOD13Q1 · NASA POWER · OCHA COD-AB · © OpenStreetMap</span>
        </div>
      </footer>
    </div>
  );
}
