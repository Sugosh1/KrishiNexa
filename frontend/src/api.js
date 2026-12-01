import { t } from './i18n/index.js'

// The session token of whoever is signed in on this tab. Each tab keeps its own (sessionStorage), so a
// farmer and a buyer can be tested side by side; a new tab starts signed in as the last account used in
// this browser (localStorage). Signing out removes the token from both.
const TOKEN_KEY = 'kn_session'
const SIGNED_OUT_KEY = 'kn_signed_out'

export const session = {
  get: () => {
    const mine = sessionStorage.getItem(TOKEN_KEY)
    if (mine || sessionStorage.getItem(SIGNED_OUT_KEY)) return mine
    const last = localStorage.getItem(TOKEN_KEY)
    if (last) sessionStorage.setItem(TOKEN_KEY, last)
    return last
  },
  set: (token) => {
    sessionStorage.setItem(TOKEN_KEY, token)
    sessionStorage.removeItem(SIGNED_OUT_KEY)
    localStorage.setItem(TOKEN_KEY, token)
  },
  /** Sign out this tab. Other tabs signed in with another account keep it. */
  clear: () => {
    const token = sessionStorage.getItem(TOKEN_KEY)
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.setItem(SIGNED_OUT_KEY, '1')
    if (token && localStorage.getItem(TOKEN_KEY) === token) localStorage.removeItem(TOKEN_KEY)
  },
}

// Some proxies (the Snowsight preview) drop the Authorization header. The server says so in /api/config
// (session_in_url); then the token also goes in the URL as ?session=.
let tokenInUrl = false
export const setTokenInUrl = (on) => { tokenInUrl = Boolean(on) }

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

function withSession(path) {
  const token = session.get()
  if (!token || !tokenInUrl) return path
  return `${path}${path.includes('?') ? '&' : '?'}session=${encodeURIComponent(token)}`
}

function authHeaders() {
  const token = session.get()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

/** fetch wrapper: JSON-encodes plain objects, throws ApiError on failure. */
export async function api(path, { method = 'GET', body, form, signal } = {}) {
  const headers = authHeaders()
  let payload
  if (form) payload = form
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res
  try {
    res = await fetch(withSession(path), { method, headers, body: payload, signal })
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

/** Downloads a file (e.g. the invoice PDF) as the signed-in user and saves it with the server's file name. */
export async function download(path, fallbackName) {
  let res
  try {
    res = await fetch(withSession(path), { headers: authHeaders() })
  } catch {
    throw new ApiError(0, t('error.network'))
  }
  if (!res.ok) {
    let data = null
    try { data = await res.json() } catch { data = null }
    throw parseError(res.status, data)
  }
  const name = /filename="([^"]+)"/.exec(res.headers.get('content-disposition') || '')?.[1] || fallbackName
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
  return name
}

export function wsUrl(path) {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}${path}`
}
