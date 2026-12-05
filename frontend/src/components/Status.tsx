// =====================================================================================
// Status.tsx - TWO SMALL BOXES used by every page:
//   <Loading />          "Loading..." while waiting for the server
//   <ErrorBox error=.../> a red box with the error message
// =====================================================================================
import { useTranslation } from "react-i18next";

export function Loading() {
  const { t } = useTranslation();
  return <div className="card animate-pulse text-black/60">{t("common.loading")}</div>;
}

export function ErrorBox({ error }: { error: unknown }) {
  const { t } = useTranslation();
  const message = error instanceof Error ? error.message : String(error);
  return (
    <div role="alert" className="card border-stress/40 bg-stress/5 text-stress">
      <b>{t("common.error")}:</b> {message}
    </div>
  );
}
