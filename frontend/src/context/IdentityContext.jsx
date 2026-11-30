import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api, userName } from '../api.js'
import { DEFAULTS } from '../config.js'

/**
 * Who is signed in on this tab. No password: a new person enters name, phone and location the first
 * time they sell or bid (the name becomes their user name). An existing user signs in by name only.
 */
const IdentityContext = createContext(null)

export function IdentityProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(userName.get()))
  const [config, setConfig] = useState(DEFAULTS)
  const [details, setDetails] = useState({ open: false, defaults: {} })
  const [signInOpen, setSignInOpen] = useState(false)
  // Bumped on sign in / sign out so pages remount and fetch the new user's data.
  const [sessionKey, setSessionKey] = useState(0)
  const afterDetails = useRef(null)

  // Load the user remembered for this tab. If that name no longer exists (e.g. demo data was reset), forget it.
  useEffect(() => {
    const name = userName.get()
    if (!name) return
    api(`/api/users/${encodeURIComponent(name)}`)
      .then(setUser)
      .catch((e) => { if (e.status === 404) userName.clear() })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => { api('/api/config').then((c) => setConfig({ ...DEFAULTS, ...c })).catch(() => {}) }, [])

  /** A new user entered their details during a sale or bid; continue that action as them. */
  const completeIdentity = useCallback((me) => {
    userName.set(me.name)
    setUser(me)
    setDetails({ open: false, defaults: {} })
    const fn = afterDetails.current
    afterDetails.current = null
    window.dispatchEvent(new Event('kn:identified'))
    if (fn) setTimeout(() => fn(me), 0)
  }, [])

  /** Run `fn` now if someone is signed in; otherwise ask a new user for their details first, then run it. */
  const requireIdentity = useCallback((fn, defaults = {}) => {
    if (user) { fn?.(user); return }
    afterDetails.current = fn || null
    setDetails({ open: true, defaults })
  }, [user])

  /** Sign in as an existing user by name. Throws ApiError (404) if there is no such user. */
  const signIn = useCallback(async (name) => {
    const me = await api(`/api/users/${encodeURIComponent(name.trim())}`)
    userName.set(me.name)
    setUser(me)
    setSignInOpen(false)
    setSessionKey((k) => k + 1)
    window.dispatchEvent(new Event('kn:identified'))
    return me
  }, [])

  const signOut = useCallback(() => {
    userName.clear()
    setUser(null)
    setSessionKey((k) => k + 1)
    window.dispatchEvent(new Event('kn:identified'))
  }, [])

  const value = {
    user, loading, config, requireIdentity, completeIdentity, details, signIn, signOut, sessionKey,
    signInOpen, openSignIn: () => setSignInOpen(true), closeSignIn: () => setSignInOpen(false),
    openNewUser: () => { setSignInOpen(false); afterDetails.current = null; setDetails({ open: true, defaults: {} }) },
    closeDetails: () => { afterDetails.current = null; setDetails({ open: false, defaults: {} }) },
  }
  return <IdentityContext.Provider value={value}>{children}</IdentityContext.Provider>
}

export const useIdentity = () => useContext(IdentityContext)
