import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api, session, setTokenInUrl } from '../api.js'
import { DEFAULTS } from '../config.js'

/**
 * Who is signed in on this tab. People sign in with their Gmail address and password, or create an account
 * (user name, phone, location, email, password). Browsing needs no account; selling, bidding, chat, orders
 * and rewards do: those actions open the sign-in window first and then carry on.
 */
const IdentityContext = createContext(null)

export function IdentityProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(session.get()))
  const [config, setConfig] = useState(DEFAULTS)
  const [auth, setAuth] = useState(null) // null | 'signin' | 'signup'
  // Bumped on sign in / sign out so pages remount and fetch the new user's data.
  const [sessionKey, setSessionKey] = useState(0)
  const afterAuth = useRef(null)

  // Config first (it says whether the token must also go in the URL), then the signed-in user, if any.
  useEffect(() => {
    let alive = true
    api('/api/config')
      .then((c) => { setTokenInUrl(c.session_in_url); if (alive) setConfig({ ...DEFAULTS, ...c }) })
      .catch(() => {})
      .finally(() => {
        if (!session.get()) { setLoading(false); return }
        api('/api/auth/me')
          .then((me) => alive && setUser(me))
          .catch((e) => { if (e.status === 401) session.clear() }) // expired, or demo data was reset
          .finally(() => alive && setLoading(false))
      })
    return () => { alive = false }
  }, [])

  /** Signed in or signed up: remember the token, then carry on with what the person was doing. */
  const completeAuth = useCallback(({ token, user: me }) => {
    session.set(token)
    setUser(me)
    setAuth(null)
    const fn = afterAuth.current
    afterAuth.current = null
    window.dispatchEvent(new Event('kn:identified'))
    if (fn) setTimeout(() => fn(me), 0)
    else setSessionKey((k) => k + 1)
  }, [])

  /** Run `fn` now if someone is signed in; otherwise ask them to sign in first, then run it. */
  const requireIdentity = useCallback((fn) => {
    if (user) { fn?.(user); return }
    afterAuth.current = fn || null
    setAuth('signin')
  }, [user])

  const signOut = useCallback(() => {
    api('/api/auth/logout', { method: 'POST' }).catch(() => {})
    session.clear()
    setUser(null)
    setSessionKey((k) => k + 1)
    window.dispatchEvent(new Event('kn:identified'))
  }, [])

  /** Reload the signed-in user (e.g. after a bid is withdrawn the spam rate changes). */
  const refreshMe = useCallback(() => {
    if (session.get()) api('/api/auth/me').then(setUser).catch(() => {})
  }, [])

  const value = {
    user, loading, config, requireIdentity, completeAuth, signOut, refreshMe, sessionKey, auth,
    openSignIn: () => { afterAuth.current = null; setAuth('signin') },
    openSignUp: () => setAuth('signup'),
    switchAuth: (mode) => setAuth(mode),
    closeAuth: () => { afterAuth.current = null; setAuth(null) },
  }
  return <IdentityContext.Provider value={value}>{children}</IdentityContext.Provider>
}

export const useIdentity = () => useContext(IdentityContext)
