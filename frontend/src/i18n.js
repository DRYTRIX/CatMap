import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import LanguageDetector from "i18next-browser-languagedetector";

import en from "./locales/en.json";

const STORAGE_KEY = "catmap_lang";

// English is bundled (it is also the fallback); the other languages are
// separate chunks fetched only by visitors who use them, so nobody downloads
// four copies of every string.
const LOADERS = {
  nl: () => import("./locales/nl.json"),
  fr: () => import("./locales/fr.json"),
  de: () => import("./locales/de.json"),
};

const lazyLocales = {
  type: "backend",
  init() {},
  read(language, _namespace, callback) {
    const load = LOADERS[language];
    if (!load) {
      callback(null, {});
      return;
    }
    load()
      .then((mod) => callback(null, mod.default))
      .catch((err) => callback(err, null));
  },
};

// Resolves once the detected language is ready; main.jsx waits for it so the
// first paint is already in the right language.
export const i18nReady = i18n
  .use(lazyLocales)
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: { en: { translation: en } },
    partialBundledLanguages: true,
    fallbackLng: "en",
    supportedLngs: ["en", "nl", "fr", "de"],
    interpolation: { escapeValue: false },
    detection: {
      order: ["localStorage", "navigator"],
      lookupLocalStorage: STORAGE_KEY,
      caches: ["localStorage"],
    },
  })
  .catch(() => {});

i18n.on("languageChanged", (lng) => {
  document.documentElement.lang = lng;
});

document.documentElement.lang = i18n.language || "en";

export { STORAGE_KEY };
export default i18n;
