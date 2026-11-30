"""
Run the whole ML pipeline in order:
    python -m ml.run_pipeline              # everything, including training
    python -m ml.run_pipeline --skip-train # reuse the saved models (monthly update)
    python -m ml.run_pipeline --no-db      # do not write to PostgreSQL
(Weather is downloaded separately with: python -m ml.fetch_weather)
"""
import argparse
import logging
import time

from ml import clean, config as C, districts, evaluate, export, features, knn, predict, train

log = logging.getLogger("ml.pipeline")


def main() -> None:
    ap = argparse.ArgumentParser(description="Farm Alert ML pipeline")
    ap.add_argument("--skip-train", action="store_true", help="reuse saved LightGBM model and cut-offs")
    ap.add_argument("--no-db", action="store_true", help="skip loading results into PostgreSQL")
    args = ap.parse_args()
    C.setup_logging()

    if args.skip_train and not (C.MODEL_FILE.exists() and C.CUTOFF_FILE.exists()):
        raise SystemExit("--skip-train: no saved model in artifacts/. Run without --skip-train once.")

    start = time.time()
    steps = [("1 clean NDVI -> monthly", clean.run),
             ("2 districts (spatial join)", districts.run),
             ("3 features + climatology", features.run)]
    if not args.skip_train:
        steps.append(("4 train LightGBM + level cut-offs", train.run))
    steps += [("5 predictions + levels + SHAP", predict.run),
              ("6 kNN similar seasons", knn.run),
              ("7 evaluation on test years", lambda: evaluate.print_summary(evaluate.run())),
              ("8 export tables (CSV)", export.run)]
    if not args.no_db:
        from ml import load_db
        steps.append(("9 load PostgreSQL", load_db.run))
    for name, fn in steps:
        log.info("===== step %s =====", name)
        fn()
    log.info("pipeline done in %.0f s", time.time() - start)


if __name__ == "__main__":
    main()
