import { Link } from 'react-router-dom'
import CropCard from '../components/CropCard.jsx'
import Icon from '../components/Icon.jsx'
import { EmptyState, ErrorState, Loading, PageHeader, StatusPill } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t } from '../i18n/index.js'
import { perKg } from '../lib/format.js'

export default function MyBids() {
  const { user } = useIdentity()
  const { data, loading, error, reload } = useFetch('/api/bids/mine')
  return (
    <div>
      <PageHeader title={t('user.myBids')} />
      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !data.length ? (
        <EmptyState icon="🔨" title={t('myBids.empty')}><Link to="/#auctions" className="btn-primary mt-2">{t('hero.bid')}</Link></EmptyState>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data.map((b) => (
            <div key={b.id} className="space-y-1.5">
              <div className="flex items-center justify-between gap-2 px-1">
                <StatusPill status={b.my_status} label={b.my_status === 'backup' ? t('myBids.backupRank', { n: b.backup_rank === 'backup1' ? 1 : 2 }) : undefined} />
                <span className="text-sm">{t('myBids.yourBid')}: <b>{perKg(b.my_top_bid)}</b></span>
              </div>
              <CropCard listing={b} className="w-full" />
              {b.my_status === 'won' && (
                <Link to={`/chats?listing=${b.id}&buyer=${user.id}`} className="btn-outline btn-sm w-full"><Icon name="chat" /> {t('chat.withFarmer')}</Link>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
