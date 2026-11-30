import { useTranslation } from "react-i18next";

/** Loading and error states shared by all pages. */
export function Loading() {
  const { t } = useTranslation();
  return <div className="card animate-pulse text-black/60">{t("common.loading")}</div>;
}

export function ErrorBox({ error }: { error: unknown }) {
  const { t } = useTranslation();
  const msg = error instanceof Error ? error.message : String(error);
  return (
    <div role="alert" className="card border-stress/40 bg-stress/5 text-stress">
      <b>{t("common.error")}:</b> {msg}
    </div>
  );
}
