import { useState } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState, ErrorState, Loading, PageHeader, StatusPill } from '../components/ui.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import { dateTime, kg, perKg, rupees } from '../lib/format.js'

/** Buyer and farmer dashboards for escrow: every deal's payment status, with a link to act on it. */
export default function Payments() {
  const { data, loading, error, reload } = useFetch('/api/payments/mine')
  const [tab, setTab] = useState('as_buyer')
  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const rows = data[tab]
  return (
    <div className="space-y-4 max-w-3xl">
      <PageHeader title={`🔒 ${t('payments.title')}`}><Link to="/wallet" className="btn-outline btn-sm">👛 {t('wallet.title')}</Link></PageHeader>
      <p className="text-soil-700">{t('payments.intro')}</p>
      <div role="tablist" className="grid grid-cols-2 gap-2">
        {[['as_buyer', t('payments.asBuyer')], ['as_farmer', t('payments.asFarmer')]].map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'btn-primary' : 'btn-outline'} onClick={() => setTab(k)}>
            {label} ({data[k].length})
          </button>
        ))}
      </div>
      {!rows.length ? <EmptyState icon="🔒" title={t('payments.empty')} /> : (
        <ul className="space-y-3">
          {rows.map((p) => (
            <li key={p.id} className="card p-4 flex flex-wrap items-center gap-3 justify-between">
              <div className="min-w-0">
                <p className="font-bold">{tName('crop', p.crop_name)} · {tab === 'as_buyer' ? t('payments.from', { name: p.farmer.name }) : t('payments.to', { name: p.buyer.name })}</p>
                <p className="text-sm text-soil-700">{perKg(p.price_per_kg)} × {kg(p.quantity_kg)} = <b>{rupees(p.amount)}</b></p>
                <p className="text-sm text-soil-600">{hint(p, tab)}</p>
              </div>
              <div className="flex flex-col items-end gap-2">
                <StatusPill status={p.status} label={t(`escrow.status.${p.status}`)} />
                <Link to={`/listings/${p.listing_id}`} className="btn-outline btn-sm">{needsMe(p) ? t('payments.actNow') : t('payments.view')} →</Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

const needsMe = (p) => p.can.pay || p.can.confirm || p.can.respond

function hint(p, tab) {
  if (p.status === 'PAYMENT_HELD') return t(tab === 'as_buyer' ? 'payments.heldBuyer' : 'payments.heldFarmer', { when: dateTime(p.release_at) })
  if (p.status === 'COMPLETED' || p.status === 'PARTIALLY_SETTLED') return t('payments.released', { amount: rupees(p.released), when: dateTime(p.settled_at) })
  if (p.status === 'REFUNDED') return t('payments.refunded', { amount: rupees(p.refunded) })
  if (p.status === 'DISPUTED') return t('payments.disputed')
  return tab === 'as_buyer' ? t('payments.payNow') : t('payments.waiting')
}
