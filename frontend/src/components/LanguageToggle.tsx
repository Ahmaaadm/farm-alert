import { useTranslation } from "react-i18next";

export default function LanguageToggle() {
  const { i18n } = useTranslation();
  const next = i18n.language === "ar" ? "en" : "ar";
  return (
    <button
      onClick={() => i18n.changeLanguage(next)}
      className="rounded-xl border border-white/30 px-3 py-2 text-sm hover:bg-white/10"
      aria-label="Switch language"
    >
      {next === "ar" ? "العربية" : "English"}
    </button>
  );
}
