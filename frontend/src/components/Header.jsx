import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { APP_NAME } from '../config.js'
import { rupees } from '../lib/format.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { t } from '../i18n/index.js'
import ChatButton from './ChatButton.jsx'
import LanguageButton from './LanguageButton.jsx'
import NotificationBell from './NotificationBell.jsx'
import Sidebar from './Sidebar.jsx'

export default function Header() {
  const { user, openSignIn, signOut } = useIdentity()
  const [menuOpen, setMenuOpen] = useState(false)
  const [userOpen, setUserOpen] = useState(false)
  const userBox = useRef(null)

  useEffect(() => {
    if (!userOpen) return
    const onDown = (e) => userBox.current && !userBox.current.contains(e.target) && setUserOpen(false)
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [userOpen])

  return (
    <>
      <header className="sticky top-0 z-30 bg-leaf-800 text-white shadow">
        <div className="max-w-6xl mx-auto flex items-center gap-1 sm:gap-2 px-2 sm:px-4 h-16">
          <button className="p-2.5 rounded-xl hover:bg-leaf-700" onClick={() => setMenuOpen(true)} aria-label={t('nav.open')} aria-expanded={menuOpen}>
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg>
          </button>
          <Link to="/" className="flex items-center gap-2 font-extrabold text-xl sm:text-2xl tracking-tight mr-auto">
            <img src="/favicon.svg" alt="" className="w-8 h-8" /> <span className="hidden min-[400px]:inline">{APP_NAME}</span>
          </Link>

          <LanguageButton />

          {/* Only admin accounts see the Admin page (the server checks too). */}
          {user?.is_admin && (
            <Link to="/admin" className="rounded-xl px-2.5 sm:px-3 py-2 font-semibold whitespace-nowrap bg-leaf-700 hover:bg-leaf-600"><span className="hidden min-[400px]:inline">🛠️ </span>{t('nav.admin')}</Link>
          )}

          {/* keyed by user so a different user's notifications load at once after switching */}
          {user && <ChatButton key={`chat-${user.name}`} />}
          {user && <NotificationBell key={user.name} />}

          {/* Signed in: the user name opens the account menu. */}
          {user && (
            <div className="relative" ref={userBox}>
              <button className="flex items-center gap-2 rounded-xl px-2.5 py-2 hover:bg-leaf-700 max-w-[9rem] sm:max-w-[14rem]" onClick={() => setUserOpen((o) => !o)} aria-expanded={userOpen} aria-label={user.name}>
                <span className="w-8 h-8 rounded-full bg-harvest-500 text-soil-900 font-bold flex items-center justify-center shrink-0">{user.name?.[0]?.toUpperCase() || '?'}</span>
                <span className="truncate font-semibold hidden sm:inline">{user.name}</span>
              </button>
              {userOpen && (
                <div className="absolute right-0 mt-2 w-60 bg-white text-soil-900 rounded-2xl shadow-xl border border-soil-100 overflow-hidden z-50">
                  <div className="px-4 py-3 border-b border-soil-100">
                    <p className="font-bold truncate">{user.name}</p>
                    <p className="text-sm text-soil-600 truncate">{user.email}</p>
                    <p className="text-sm text-soil-600">{t(`label.${user.label}`)}</p>
                    <p className="text-sm font-semibold text-leaf-800">👛 {rupees(user.wallet ?? 0)}</p>
                  </div>
                  {[{ to: '/my-listings', label: t('user.myListings') }, { to: '/my-bids', label: t('user.myBids') }, { to: '/wallet', label: t('wallet.title') }, { to: '/payments', label: t('payments.title') }, { to: '/my-orders', label: t('user.myOrders') }, { to: '/chats', label: t('user.chats') }, { to: '/rewards', label: t('nav.rewards') }].map((l) => (
                    <Link key={l.to} to={l.to} onClick={() => setUserOpen(false)} className="block px-4 py-3 font-medium hover:bg-leaf-50">{l.label}</Link>
                  ))}
                  <button className="w-full text-left px-4 py-3 font-semibold text-red-700 hover:bg-red-50 border-t border-soil-100" onClick={() => { setUserOpen(false); signOut() }}>
                    🚪 {t('user.signOut')}
                  </button>
                </div>
              )}
            </div>
          )}
          {user ? (
            <button className="rounded-xl px-3 py-2 font-semibold hover:bg-leaf-700 hidden sm:inline-flex items-center gap-1" onClick={signOut}>🚪 {t('user.signOut')}</button>
          ) : (
            <button className="rounded-xl px-3 py-2 font-semibold whitespace-nowrap bg-harvest-500 text-soil-900 hover:bg-harvest-400" onClick={openSignIn}>{t('user.signIn')}</button>
          )}
        </div>
      </header>
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
    </>
  )
}
