import { useState } from 'react'
import { Link } from 'react-router-dom'
import CropCard from '../components/CropCard.jsx'
import InvoiceButton from '../components/InvoiceButton.jsx'
import { SpamChip } from '../components/BidGraph.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { EmptyState, ErrorState, Loading, Notice, PageHeader } from '../components/ui.jsx'
import { useFetch } from '../hooks/useData.js'
import { t } from '../i18n/index.js'

const TABS = [
  { key: 'all', match: () => true },
  { key: 'active', match: (l) => l.status === 'active' },
  { key: 'closed', match: (l) => l.status === 'closed' || l.status === 'deal_pending' },
  { key: 'sold', match: (l) => l.status === 'sold' },
  { key: 'cancelled', match: (l) => l.status === 'cancelled' },
]

export default function MyListings() {
  const { user } = useIdentity()
  const { data, loading, error, reload } = useFetch('/api/listings/mine')
  const [tab, setTab] = useState('all')

  const list = data || []
  const shown = list.filter(TABS.find((x) => x.key === tab).match)
  const needAction = list.filter((l) => l.status === 'closed')
  const reminders = list.filter((l) => l.needs_reminder)

  return (
    <div>
      <PageHeader title={t('user.myListings')}>
        {user?.spam && <span className="text-sm">{t('spam.yoursFarmer')} <SpamChip spam={user.spam.as_farmer} /></span>}
        <Link to="/sell" className="btn-primary">+ {t('sell.cta')}</Link>
      </PageHeader>
      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !list.length ? (
        <EmptyState title={t('myListings.empty')}><Link to="/sell" className="btn-primary mt-2">{t('sell.cta')}</Link></EmptyState>
      ) : (
        <>
          {reminders.length > 0 && <div className="mb-4"><Notice kind="warn">⏰ {t('myListings.reminder', { n: reminders.length })}</Notice></div>}
          {needAction.length > 0 && !reminders.length && <div className="mb-4"><Notice>{t('myListings.needAction', { n: needAction.length })}</Notice></div>}
          <div className="flex gap-2 overflow-x-auto pb-2 mb-3" role="tablist">
            {TABS.map((x) => {
              const n = list.filter(x.match).length
              return (
                <button key={x.key} role="tab" aria-selected={tab === x.key} onClick={() => setTab(x.key)}
                  className={`btn-sm rounded-full px-4 font-semibold whitespace-nowrap ${tab === x.key ? 'bg-leaf-700 text-white' : 'bg-white border border-soil-200'}`}>
                  {t(`myListings.tab.${x.key}`)} ({n})
                </button>
              )
            })}
          </div>
          {!shown.length ? <EmptyState title={t('myListings.emptyTab')} /> : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {shown.map((l) => (
                <div key={l.id} className="space-y-1.5">
                  <CropCard listing={l} className="w-full"
                    extra={l.status === 'closed' ? <span className="chip bg-red-600 text-white">{l.bidder_count ? t('myListings.choose') : t('select.noBids')}</span>
                      : l.parent_id ? <span className="chip bg-leaf-100 text-leaf-800">🔁 {t('myListings.rest')}</span> : null} />
                  {l.status === 'sold' && <InvoiceButton listingId={l.id} className="btn-outline btn-sm w-full" />}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
