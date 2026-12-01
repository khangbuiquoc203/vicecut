import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./en.json";
import vi from "./vi.json";

// English UI (ADR 0003); Vietnamese kept as a translation. Every UI string lives in en.json / vi.json.
void i18n.use(initReactI18next).init({
  resources: { vi: { translation: vi }, en: { translation: en } },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false }, // React already escapes
});

export { i18n };
export { useTranslation } from "react-i18next";
