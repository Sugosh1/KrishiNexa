import { Link } from 'react-router-dom'
import { EmptyState, ErrorState, Loading, PageHeader, StatusPill } from '../components/ui.jsx'
import { useFetch } from '../hooks/useData.js'
import { t } from '../i18n/index.js'
import { dateTime, rupees } from '../lib/format.js'

export const orderStatus = (s) => (s === 'cancelled' ? 'order_cancelled' : s)

export default function MyOrders() {
  const { data, loading, error, reload } = useFetch('/api/shop/orders/mine')
  return (
    <div className="max-w-3xl">
      <PageHeader title={t('orders.title')}>
        <Link to="/shop" className="btn-outline btn-sm">🛒 {t('orders.shop')}</Link>
      </PageHeader>
      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !data.length ? (
        <EmptyState icon="🛒" title={t('orders.empty')}><Link to="/shop" className="btn-primary mt-2">{t('orders.shop')}</Link></EmptyState>
      ) : (
        <ul className="space-y-3">
          {data.map((o) => (
            <li key={o.id} className="card p-3 sm:p-4 flex gap-3">
              <img src={o.product.photo_url} alt="" className="w-20 h-20 sm:w-24 sm:h-24 rounded-xl object-cover bg-soil-50 shrink-0" />
              <div className="min-w-0 flex-1 space-y-0.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm text-soil-600">{t('orders.number', { id: o.id })} · {dateTime(o.created_at)}</span>
                  <StatusPill status={orderStatus(o.status)} />
                </div>
                <p className="font-bold leading-snug">{o.product.name}</p>
                <p className="text-sm text-soil-600">{o.product.brand} · {t('orders.qty', { n: o.quantity })} × {rupees(o.unit_price)}</p>
                {o.coupon_code && <p className="text-sm font-semibold text-leaf-800">🎁 {t('orders.couponUsed', { code: o.coupon_code, amount: rupees(o.discount) })}</p>}
                <p className="text-lg font-extrabold text-soil-900">{rupees(o.total)}</p>
                <p className="text-sm text-soil-600 break-words">{t('orders.deliverTo', { address: o.address })}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
