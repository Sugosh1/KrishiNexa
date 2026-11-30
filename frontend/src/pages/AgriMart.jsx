import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import BuyNowModal from '../components/BuyNowModal.jsx'
import { EmptyState, ErrorState, Loading, Notice, PageHeader } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t } from '../i18n/index.js'
import { rupees } from '../lib/format.js'

const CATEGORIES = ['all', 'seeds', 'fertilizers', 'equipment']

/** AgriMart: products added by admins. Anyone can buy (cash on delivery); farmers can use reward coupons. */
export default function AgriMart() {
  const { user, config, requireIdentity } = useIdentity()
  const { data, loading, error, reload } = useFetch('/api/shop/products')
  const rewards = useFetch(user ? '/api/rewards' : null)
  const [cat, setCat] = useState('all')
  const [q, setQ] = useState('')
  const [buying, setBuying] = useState(null)

  const products = data?.products || []
  const counts = useMemo(() => products.reduce((m, p) => ({ ...m, [p.category]: (m[p.category] || 0) + 1 }), { all: products.length }), [products])
  const term = q.trim().toLowerCase()
  const shown = products.filter((p) => (cat === 'all' || p.category === cat)
    && (!term || p.name.toLowerCase().includes(term) || p.brand.toLowerCase().includes(term)))
  const coupons = rewards.data?.available || 0

  return (
    <div>
      <PageHeader title={t('agrimart.title')}>
        <div className="flex flex-wrap gap-2">
          {user && <Link to="/my-orders" className="btn-ghost btn-sm border border-soil-200">{t('agrimart.myOrders')}</Link>}
          <Link to="/admin?tab=products" className="btn-outline btn-sm">+ {t('agrimart.addProduct')}</Link>
        </div>
      </PageHeader>
      <p className="-mt-3 mb-4 text-soil-700">{t('agrimart.subtitle')}</p>

      {coupons > 0 && (
        <div className="mb-4">
          <Notice kind="success">
            🎁 {t('agrimart.couponBanner', { n: coupons, p: config.reward_percent })}{' '}
            <Link to="/rewards" className="font-semibold underline">{t('nav.rewards')}</Link>
          </Notice>
        </div>
      )}

      <div className="card p-3 sm:p-4 mb-5 space-y-3">
        <div className="flex gap-2 overflow-x-auto pb-1" role="tablist" aria-label={t('admin.pCategory')}>
          {CATEGORIES.map((k) => (
            <button key={k} role="tab" aria-selected={cat === k} onClick={() => setCat(k)}
              className={`btn-sm rounded-full px-4 font-semibold whitespace-nowrap ${cat === k ? 'bg-leaf-700 text-white' : 'bg-white border border-soil-200 text-soil-800'}`}>
              {t(`agrimart.cat.${k}`)} <span className={cat === k ? 'text-leaf-100' : 'text-soil-500'}>({counts[k] || 0})</span>
            </button>
          ))}
        </div>
        <label className="block">
          <span className="sr-only">{t('agrimart.search')}</span>
          <input type="search" className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('agrimart.searchPh')} />
        </label>
      </div>

      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !shown.length ? (
        <EmptyState icon="🔍" title={t('agrimart.empty')}>{t('agrimart.emptyHint')}</EmptyState>
      ) : (
        <ul className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 sm:gap-4">
          {shown.map((p) => <ProductCard key={p.id} p={p} onBuy={() => requireIdentity(() => setBuying(p))} />)}
        </ul>
      )}
      <p className="mt-5 text-sm text-soil-500">{t('agrimart.sampleNote')}</p>

      {buying && (
        <BuyNowModal product={buying} onClose={() => setBuying(null)}
          onBought={() => { reload(); rewards.reload() }} />
      )}
    </div>
  )
}

function ProductCard({ p, onBuy }) {
  const out = p.stock <= 0
  return (
    <li className="card overflow-hidden flex flex-col">
      <img src={p.photo_url} alt={p.name} loading="lazy" className={`w-full aspect-square object-cover bg-soil-50 ${out ? 'opacity-60' : ''}`} />
      <div className="p-3 flex flex-col gap-1 flex-1">
        <span className="chip bg-leaf-50 text-leaf-800 self-start">{t(`agrimart.cat.${p.category}`)}</span>
        <p className="font-bold leading-snug text-soil-900 line-clamp-2" title={p.name}>{p.name}</p>
        <p className="text-sm text-soil-600 truncate">{p.brand}</p>
        <p className="text-xl font-extrabold text-leaf-800 mt-auto pt-1">{rupees(p.price)}</p>
        <p className={`text-sm font-medium ${out ? 'text-red-700' : p.stock <= 5 ? 'text-harvest-600' : 'text-soil-600'}`}>
          {out ? t('agrimart.outOfStock') : p.stock <= 5 ? t('agrimart.fewLeft', { n: p.stock }) : t('agrimart.inStock', { n: p.stock })}
        </p>
        <button className="btn-primary btn-sm mt-1 w-full" disabled={out} onClick={onBuy}>{t('agrimart.buyNow')}</button>
      </div>
    </li>
  )
}
