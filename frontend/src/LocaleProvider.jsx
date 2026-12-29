import { useEffect, useMemo, useState } from 'react';
import { I18nContext, translate } from './i18n';

const LANGUAGE_STORAGE_KEY = 'the-ai-counsel-ui-language';

function getInitialLanguage() {
  try {
    const saved = localStorage.getItem(LANGUAGE_STORAGE_KEY);
    if (saved === 'zh-TW' || saved === 'pl') return saved;
    // Earlier releases persisted English even without an explicit selection.
    return saved === 'en' && localStorage.getItem('counsel-language-chosen') ? 'en' : 'pl';
  } catch {
    return 'pl';
  }
}

export default function LocaleProvider({ children }) {
  const [language, setLanguage] = useState(getInitialLanguage);

  useEffect(() => {
    document.documentElement.lang = language;
    try {
      localStorage.setItem(LANGUAGE_STORAGE_KEY, language);
    } catch {
      // Keep the selected language for this session when storage is unavailable.
    }
  }, [language]);

  const context = useMemo(() => ({
    language,
    setLanguage: next => {
      try { localStorage.setItem('counsel-language-chosen', '1'); } catch { /* session only */ }
      setLanguage(next);
    },
    t: (source, values) => translate(source, language, values),
  }), [language]);

  return <I18nContext.Provider value={context}>{children}</I18nContext.Provider>;
}
