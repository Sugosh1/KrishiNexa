import { t } from './i18n/index.js'

// The user name of whoever is signed in. There is no password: the name is the identity.
// Each browser tab has its own user (sessionStorage), so several users can be tested side by side.
// A new tab starts as the last user signed in anywhere in this browser (localStorage).
const NAME_KEY = 'kn_user_name'
const SIGNED_OUT_KEY = 'kn_signed_out'

export const userName = {
  get: () => {
    const mine = sessionStorage.getItem(NAME_KEY)
    if (mine || sessionStorage.getItem(SIGNED_OUT_KEY)) return mine
    const last = localStorage.getItem(NAME_KEY)
    if (last) sessionStorage.setItem(NAME_KEY, last)
    return last
  },
  set: (name) => {
    sessionStorage.setItem(NAME_KEY, name)
    sessionStorage.removeItem(SIGNED_OUT_KEY)
    localStorage.setItem(NAME_KEY, name)
  },
  /** Sign out this tab only. Other tabs keep their user. */
  clear: () => {
    const name = sessionStorage.getItem(NAME_KEY)
    sessionStorage.removeItem(NAME_KEY)
    sessionStorage.setItem(SIGNED_OUT_KEY, '1')
    if (name && localStorage.getItem(NAME_KEY) === name) localStorage.removeItem(NAME_KEY)
  },
}

export class ApiError extends Error {
  constructor(status, message, fields = {}, extra = {}) {
    super(message)
    this.status = status
    this.fields = fields
    this.extra = extra
  }
}

function parseError(status, body) {
  const d = body?.detail
  if (typeof d === 'string') return new ApiError(status, d)
  if (Array.isArray(d)) {
    // FastAPI/pydantic validation errors
    const fields = {}
    d.forEach((e) => { const f = e.loc?.[e.loc.length - 1]; if (f) fields[f] = e.msg })
    return new ApiError(status, t('error.checkFields'), fields)
  }
  if (d && typeof d === 'object') return new ApiError(status, d.message || t('error.generic'), d.fields || {}, d)
  return new ApiError(status, t('error.generic'))
}

/** Adds ?user=<name> so the server knows who is acting. A URL parameter (not a header or cookie)
 *  is used on purpose: the Snowsight preview and other proxies drop custom headers. */
function withUser(path) {
  const name = userName.get()
  if (!name) return path
  return `${path}${path.includes('?') ? '&' : '?'}user=${encodeURIComponent(name)}`
}

/** fetch wrapper: JSON-encodes plain objects, throws ApiError on failure. */
export async function api(path, { method = 'GET', body, form, signal } = {}) {
  const headers = {}
  let payload
  if (form) payload = form
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(withUser(path), { method, headers, body: payload, signal })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError(0, t('error.network'))
  }
  const text = await res.text()
  let data = null
  try { data = text ? JSON.parse(text) : null } catch { data = null }
  if (!res.ok) throw parseError(res.status, data)
  return data
}

export function wsUrl(path) {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}${path}`
}
