import { Link } from 'react-router-dom'
import { EmptyState, ErrorState, Loading, PageHeader, StatusPill } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import { dateOnly, kg } from '../lib/format.js'

/** Rewards: a 10% AgriMart coupon for every crop sale the farmer completes with a bidder. */
export default function Rewards() {
  const { user, loading: who, config, openSignIn } = useIdentity()
  const p = config.reward_percent
  return (
    <div className="max-w-3xl">
      <PageHeader title={t('rewards.title')}>
        <Link to="/shop" className="btn-primary btn-sm">🛒 {t('rewards.shop')}</Link>
      </PageHeader>

      <section className="card p-4 sm:p-5 mb-5">
        <h2 className="font-bold text-lg mb-3">{t('rewards.how')}</h2>
        <ol className="grid sm:grid-cols-3 gap-3">
          {[t('rewards.step1'), t('rewards.step2'), t('rewards.step3', { p })].map((s, i) => (
            <li key={i} className="flex gap-3 rounded-xl bg-leaf-50 p-3">
              <span className="w-8 h-8 shrink-0 rounded-full bg-leaf-700 text-white font-bold flex items-center justify-center">{i + 1}</span>
              <span className="text-soil-800">{s}</span>
            </li>
          ))}
        </ol>
      </section>

      {who ? <Loading /> : !user ? (
        <div className="card p-6 text-center">
          <p className="text-lg font-semibold">{t('rewards.signIn')}</p>
          <button className="btn-primary mt-3" onClick={openSignIn}>{t('user.signIn')}</button>
        </div>
      ) : <CouponList p={p} />}
    </div>
  )
}

function CouponList({ p }) {
  const { data, loading, error, reload } = useFetch('/api/rewards')
  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.coupons.length) {
    return (
      <EmptyState icon="🎁" title={t('rewards.none')}>
        <p>{t('rewards.noneHint', { p })}</p>
        <Link to="/sell" className="btn-primary mt-3">{t('nav.sell')}</Link>
      </EmptyState>
    )
  }
  return (
    <div className="space-y-3">
      <p className="font-semibold text-soil-800">{t('rewards.count', { n: data.available })}</p>
      <ul className="grid sm:grid-cols-2 gap-3">
        {data.coupons.map((c) => {
          const used = c.status === 'used'
          return (
            <li key={c.id} className={`relative rounded-2xl border-2 border-dashed p-4 ${used ? 'border-soil-200 bg-soil-50 text-soil-500' : 'border-harvest-500 bg-harvest-400/10'}`}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className={`text-3xl font-extrabold ${used ? '' : 'text-leaf-800'}`}>{t('rewards.off', { p: c.percent })}</p>
                  <p className="text-sm">{t('rewards.onAgrimart')}</p>
                </div>
                <StatusPill status={c.status} />
              </div>
              <p className="mt-3 font-mono text-lg font-bold tracking-wider" data-testid="coupon-code">{c.code}</p>
              {c.sale && <p className="text-sm mt-1">{t('rewards.from', { qty: kg(c.sale.quantity_kg), crop: tName('crop', c.sale.crop_name) })}</p>}
              <p className="text-sm">{used && c.order_id ? t('rewards.usedOn', { id: c.order_id }) : t('rewards.earned', { when: dateOnly(c.created_at) })}</p>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
