// =====================================================================================
// i18n/index.ts - ENGLISH / ARABIC.
//
// All visible texts are in en.json and ar.json (same keys, two languages).
// In a page:   const { t } = useTranslation();   then   t("home.title")
// shows the text of "home.title" in the current language.
// Arabic also switches the whole page to right-to-left (RTL).
// The chosen language is remembered in the browser.
// =====================================================================================
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import ar from "./ar.json";
import en from "./en.json";

// localStorage can be missing (tests, private mode): never let it break the app.
function readLang(): string | null {
  try {
    return globalThis.localStorage?.getItem("lang") ?? null;
  } catch {
    return null;
  }
}
function saveLang(lang: string): void {
  try {
    globalThis.localStorage?.setItem?.("lang", lang);
  } catch { /* ignore */ }
}

const saved = readLang();

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ar: { translation: ar } },
  lng: saved === "ar" ? "ar" : "en",       // start with the saved language (English by default)
  fallbackLng: "en",                       // a text missing in Arabic is shown in English
  interpolation: { escapeValue: false },   // React already protects the texts
});

/** Tell the browser the language, and the direction: Arabic = right-to-left. */
export function applyDirection(lang: string): void {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
}

applyDirection(i18n.language);

// Every time the user switches language: change the direction and remember the choice.
i18n.on("languageChanged", (lng) => {
  applyDirection(lng);
  saveLang(lng);
});

export default i18n;
