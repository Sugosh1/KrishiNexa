import en from './en.js'

// To add a language: create e.g. kn.js / hi.js with the same keys and register it here.
const LANGUAGES = { en }
let current = 'en'

export function setLanguage(code) {
  if (LANGUAGES[code]) current = code
}

/** t('bid.top', { amount: 20 }) -> string with {placeholders} filled. Falls back to English, then the key. */
export function t(key, vars) {
  const str = LANGUAGES[current]?.[key] ?? en[key] ?? key
  if (!vars) return str
  return str.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? `{${k}}`))
}
