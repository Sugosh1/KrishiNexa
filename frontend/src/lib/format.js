// Formatting helpers. Prices are always shown with ₹ and "per kg".

const inr = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

export const rupees = (v) => `₹${inr.format(Number(v || 0))}`
export const perKg = (v) => `${rupees(v)} per kg`
export const kg = (v) => `${inr.format(Number(v || 0))} kg`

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
