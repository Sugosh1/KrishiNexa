import { useSyncExternalStore } from 'react'
import en from './en.js'
import hi from './hi.js'
import kn from './kn.js'

// Every visible string lives in en.js; kn.js (Kannada) and hi.js (Hindi) hold the same keys, translated.
// A key missing from a translation falls back to English. Switching is instant: no reload, no network.
const LANGUAGES = { en, kn, hi }
export const LANGUAGE_NAMES = { en: 'English', kn: 'ಕನ್ನಡ', hi: 'हिन्दी' }
const KEY = 'kn_lang'

let current = (() => {
  try { return LANGUAGES[localStorage.getItem(KEY)] ? localStorage.getItem(KEY) : 'en' } catch { return 'en' }
})()
const listeners = new Set()
document.documentElement.lang = current

export function setLanguage(code) {
  if (!LANGUAGES[code] || code === current) return
  current = code
  try { localStorage.setItem(KEY, code) } catch { /* private mode */ }
  document.documentElement.lang = code
  listeners.forEach((fn) => fn())
}

export const getLanguage = () => current

/** Re-renders the component whenever the language changes. Used once at the top of the app. */
export function useLanguage() {
  return useSyncExternalStore((fn) => { listeners.add(fn); return () => listeners.delete(fn) }, () => current)
}

/** t('bid.top', { amount: 20 }) -> string with {placeholders} filled. Falls back to English, then the key. */
export function t(key, vars) {
  const str = LANGUAGES[current]?.[key] ?? en[key] ?? key
  if (!vars) return str
  return str.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? `{${k}}`))
}

/** Translated name of something that comes from data (crop, quality grade, category), or the name as is. */
export function tName(group, name) {
  if (name == null) return name
  return LANGUAGES[current]?.[`${group}.${name}`] ?? name
}
