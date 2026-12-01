// Formatting helpers. Prices are always shown with ₹ and "per kg".
import { t } from '../i18n/index.js'

const inr = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

export const rupees = (v) => `₹${inr.format(Number(v || 0))}`
export const perKg = (v) => `${rupees(v)} ${t('common.perKg')}`
export const kg = (v) => `${inr.format(Number(v || 0))} ${t('common.kg')}`

export function dateTime(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
}

export function dateOnly(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function timeOnly(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', second: '2-digit' })
}

/** "2d 5h", "3h 12m", "4m 09s" or null when the time has passed. */
export function remaining(iso, now = Date.now()) {
  const ms = new Date(iso).getTime() - now
  if (ms <= 0) return null
  const s = Math.floor(ms / 1000)
  const d = Math.floor(s / 86400)
  const h = Math.floor((s % 86400) / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  if (d > 0) return `${d}d ${h}h`
  if (h > 0) return `${h}h ${m}m`
  return `${m}m ${String(sec).padStart(2, '0')}s`
}

export const msLeft = (iso) => new Date(iso).getTime() - Date.now()

/** Value for <input type="datetime-local"> in the user's local time. */
export function toLocalInput(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export const isValidPhone = (p) => /^[0-9]{10}$/.test(p)

// Same rule as the server: a Gmail address and nothing else.
export const isValidEmail = (e) => /^[a-z0-9](?:[a-z0-9.+]{0,62}[a-z0-9])?@gmail\.com$/.test((e || '').trim().toLowerCase())
  && !(e || '').includes('..')

/** i18n key of what is wrong with a new password, or null. */
export function passwordProblem(p, min = 8) {
  if ((p || '').length < min) return 'auth.passwordShort'
  if (!/[A-Za-z]/.test(p) || !/[0-9]/.test(p)) return 'auth.passwordMix'
  return null
}

export const total = (perKgPrice, kgQty) => Math.round(Number(perKgPrice) * Number(kgQty) * 100) / 100

/** "12%" spam rate, or null when the person has no history yet. */
export const spamText = (s) => (s && s.rate != null ? `${s.rate}%` : null)
/** Colour for a spam rate: green under 10%, amber under 30%, red from 30%. */
export const spamTone = (s) => (s?.rate == null ? 'bg-soil-100 text-soil-700'
  : s.rate < 10 ? 'bg-leaf-100 text-leaf-800' : s.rate < 30 ? 'bg-harvest-400/40 text-soil-900' : 'bg-red-100 text-red-800')

/** Short rupees for graph labels: ₹950, ₹23.4k, ₹1.25L (lakh), ₹1.2Cr (crore). */
export function compactRupees(v) {
  const n = Number(v || 0)
  const trim = (x) => String(+x.toFixed(x >= 100 ? 0 : x >= 10 ? 1 : 2))
  if (n >= 1e7) return `₹${trim(n / 1e7)}Cr`
  if (n >= 1e5) return `₹${trim(n / 1e5)}L`
  if (n >= 1e3) return `₹${trim(n / 1e3)}k`
  return `₹${trim(n)}`
}
