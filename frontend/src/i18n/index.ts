// i18next setup: English + Arabic. Arabic switches the whole page to RTL.
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import ar from "./ar.json";
import en from "./en.json";

// localStorage can be missing (tests, private mode): never let it break the app.
function readLang(): string | null {
  try { return globalThis.localStorage?.getItem("lang") ?? null; } catch { return null; }
}
function saveLang(lang: string): void {
  try { globalThis.localStorage?.setItem?.("lang", lang); } catch { /* ignore */ }
}

const saved = readLang();

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ar: { translation: ar } },
  lng: saved === "ar" ? "ar" : "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export function applyDirection(lang: string): void {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
}

applyDirection(i18n.language);
i18n.on("languageChanged", (lng) => {
  applyDirection(lng);
  saveLang(lng);
});

export default i18n;
