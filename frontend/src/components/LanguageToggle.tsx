// =====================================================================================
// LanguageToggle.tsx - THE "العربية / English" BUTTON in the top bar.
// It switches the language; i18n/index.ts then flips the page direction (RTL / LTR).
// =====================================================================================
import { useTranslation } from "react-i18next";

export default function LanguageToggle() {
  const { i18n } = useTranslation();
  const next = i18n.language === "ar" ? "en" : "ar";   // the language the button switches to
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
