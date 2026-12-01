import { lazy, Suspense, useEffect } from 'react'
import { Link, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import Header from './components/Header.jsx'
import AuthModal from './components/AuthModal.jsx'
import VoiceAgent from './components/VoiceAgent.jsx'
import { Loading } from './components/ui.jsx'
import { APP_NAME } from './config.js'
import { useIdentity } from './context/IdentityContext.jsx'
import { prefetch } from './hooks/useData.js'
import { t, useLanguage } from './i18n/index.js'
import AllAuctions from './pages/AllAuctions.jsx'
import Home from './pages/Home.jsx'
import MyBids from './pages/MyBids.jsx'
import MyListings from './pages/MyListings.jsx'
import MyOrders from './pages/MyOrders.jsx'
import Rewards from './pages/Rewards.jsx'
import SellCrop from './pages/SellCrop.jsx'

// Heavier pages (charts, admin tables) load on demand to keep the first page light on slow phones.
const ListingPage = lazy(() => import('./pages/ListingPage.jsx'))
const Admin = lazy(() => import('./pages/Admin.jsx'))
const loadCropPrice = () => import('./pages/CropPrice.jsx')
const CropPrice = lazy(loadCropPrice)
const AgriMart = lazy(() => import('./pages/AgriMart.jsx'))
const Chats = lazy(() => import('./pages/Chats.jsx'))
const Wallet = lazy(() => import('./pages/Wallet.jsx'))
const Payments = lazy(() => import('./pages/Payments.jsx'))

/** Pages about your own account: ask to sign in first. */
export function RequireDetails({ children }) {
  const { user, loading, openSignIn, openSignUp } = useIdentity()
  if (loading) return <Loading />
  if (!user) {
    return (
      <div className="card p-8 text-center max-w-md mx-auto">
        <p className="text-4xl" aria-hidden="true">👋</p>
        <p className="text-lg font-semibold mt-2">{t('details.unknownTitle')}</p>
        <p className="text-soil-700 mt-1">{t('details.unknownHint')}</p>
        <div className="flex flex-wrap justify-center gap-3 mt-4">
          <button className="btn-primary" onClick={openSignIn}>{t('user.signIn')}</button>
          <button className="btn-outline" onClick={openSignUp}>{t('auth.signUpLink')}</button>
        </div>
      </div>
    )
  }
  return children
}

/** The Admin page: admin accounts only. */
function RequireAdmin({ children }) {
  const { user, loading } = useIdentity()
  if (loading) return <Loading />
  if (!user) return <RequireDetails>{children}</RequireDetails>
  if (!user.is_admin) {
    return (
      <div className="card p-8 text-center max-w-md mx-auto">
        <p className="text-4xl" aria-hidden="true">🔒</p>
        <p className="text-lg font-semibold mt-2">{t('admin.onlyAdmins')}</p>
        <Link to="/" className="btn-primary mt-4">{t('common.home')}</Link>
      </div>
    )
  }
  return children
}

/** "← Back" on every page except Home: goes to the previous page, or Home if there is none. */
function BackButton() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  if (pathname === '/') return null
  const back = () => (window.history.state?.idx > 0 ? navigate(-1) : navigate('/'))
  return <button className="btn-ghost btn-sm -ml-2 mb-3" onClick={back}>← {t('common.back')}</button>
}

function ScrollToTop() {
  const { pathname, hash } = useLocation()
  useEffect(() => { if (!hash) window.scrollTo(0, 0) }, [pathname, hash])
  return null
}

function NotFound() {
  return (
    <div className="card p-8 text-center max-w-md mx-auto">
      <p className="text-5xl" aria-hidden="true">🌾</p>
      <p className="text-xl font-bold mt-2">{t('error.notFound')}</p>
      <Link to="/" className="btn-primary mt-4">{t('common.home')}</Link>
    </div>
  )
}

export default function App() {
  const { sessionKey } = useIdentity()
  useLanguage() // a language change re-renders every page at once
  useEffect(() => { document.title = APP_NAME }, [])
  // Crop prices start loading as soon as the site opens (after the first page has drawn), so the
  // Crop Price page shows them at once: the page code, today's prices for the home state and crop names.
  useEffect(() => {
    const start = () => {
      loadCropPrice().catch(() => {})
      prefetch('/api/prices').catch(() => {})
      prefetch('/api/prices/commodities').catch(() => {})
    }
    const id = window.requestIdleCallback ? window.requestIdleCallback(start, { timeout: 1500 }) : setTimeout(start, 300)
    return () => (window.cancelIdleCallback ? window.cancelIdleCallback(id) : clearTimeout(id))
  }, [])
  return (
    <div className="min-h-screen flex flex-col">
      <ScrollToTop />
      <Header />
      <main className="flex-1 w-full max-w-6xl mx-auto px-3 sm:px-4 py-5 sm:py-8">
        <BackButton />
        {/* key: after sign in / sign out every page remounts and loads the new user's data */}
        <Suspense key={sessionKey} fallback={<Loading />}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/auctions" element={<AllAuctions />} />
          <Route path="/listings/:id" element={<ListingPage />} />
          <Route path="/sell" element={<SellCrop />} />
          <Route path="/my-listings" element={<RequireDetails><MyListings /></RequireDetails>} />
          <Route path="/my-bids" element={<RequireDetails><MyBids /></RequireDetails>} />
          <Route path="/prices" element={<CropPrice />} />
          <Route path="/shop" element={<AgriMart />} />
          <Route path="/rewards" element={<Rewards />} />
          <Route path="/my-orders" element={<RequireDetails><MyOrders /></RequireDetails>} />
          <Route path="/chats" element={<RequireDetails><Chats /></RequireDetails>} />
          <Route path="/wallet" element={<RequireDetails><Wallet /></RequireDetails>} />
          <Route path="/payments" element={<RequireDetails><Payments /></RequireDetails>} />
          <Route path="/admin" element={<RequireAdmin><Admin /></RequireAdmin>} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        </Suspense>
      </main>
      <footer className="bg-leaf-900 text-leaf-100 text-sm">
        <div className="max-w-6xl mx-auto px-4 py-5 flex flex-wrap items-center justify-between gap-2">
          <span>© {new Date().getFullYear()} {APP_NAME}. {t('footer.tagline')}</span>
          <span>{t('footer.demo')}</span>
        </div>
      </footer>
      <AuthModal />
      {/* outside the per-user Suspense key: keeps running while it moves between pages */}
      <VoiceAgent />
    </div>
  )
}
