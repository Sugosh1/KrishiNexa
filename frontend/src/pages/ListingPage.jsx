import { Link, useLocation, useParams } from 'react-router-dom'
import BidGraph, { BidHistory } from '../components/BidGraph.jsx'
import BidPanel from '../components/BidPanel.jsx'
import Countdown from '../components/Countdown.jsx'
import Icon from '../components/Icon.jsx'
import SelectionPanel from '../components/SelectionPanel.jsx'
import { ErrorState, Loading, Notice, QualityBadge, StatusPill } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useLiveListing } from '../hooks/useLiveListing.js'
import { t } from '../i18n/index.js'
import { dateTime, kg, perKg } from '../lib/format.js'

/** One page for both roles: the seller's live view of their own listing, and the buyer's bidding page. */
export default function ListingPage() {
  const { id } = useParams()
  const { state } = useLocation()
  const { user } = useIdentity()
  const { listing, live, setLive, loading, error, reload, mode } = useLiveListing(id)

  if (loading && !listing) return <Loading />
  if (error && !listing) return <ErrorState error={error} onRetry={reload} />

  const l = listing
  const isOwner = l.is_owner
  const isActive = l.status === 'active'
  const bars = live?.bars || []
  const myBar = user && bars.find((b) => b.bidder_id === user.id)

  return (
    <div className="space-y-5">
      {state?.justCreated && <Notice kind="success">🎉 {t('listing.created')}</Notice>}
      {isOwner && l.needs_reminder && <Notice kind="warn">⏰ {t('select.reminder')}</Notice>}

      {/* Details */}
      <section className="card p-4 sm:p-5 grid sm:grid-cols-[13rem_1fr] gap-5">
        <div>
          <img src={l.photo_url} alt={l.crop_name} className="w-full aspect-square object-cover rounded-2xl bg-soil-100" />
          <h1 className="text-2xl font-extrabold text-leaf-900 text-center mt-2">{l.crop_name}</h1>
        </div>
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            {isActive ? <span className="chip bg-red-600 text-white" title={mode === 'live' ? '' : t('listing.autoRefresh')}>● {t('listing.live')}</span> : <StatusPill status={l.status} />}
            <QualityBadge grade={l.quality_grade} />
            {isOwner && <span className="chip bg-leaf-100 text-leaf-800">{t('listing.yours')}</span>}
          </div>
          <dl className="grid grid-cols-2 lg:grid-cols-3 gap-3">
            <Stat label={t('listing.farmer')} value={l.farmer_name} />
            <Stat label={t('card.base')} value={perKg(l.base_price)} />
            <Stat label={t('card.top')} value={live?.top_bid != null ? perKg(live.top_bid) : t('card.noBids')} highlight />
            <Stat label={t('card.qty')} value={kg(l.quantity_kg)} />
            <Stat label={t('listing.bidders')} value={live?.bidder_count ?? 0} />
            <Stat label={t('listing.location')} value={l.location} />
          </dl>
          <div className="rounded-xl bg-leaf-50 p-3">
            {isActive ? <Countdown closesAt={l.closes_at} onExpire={reload} /> : <p className="font-semibold">{t('listing.closedAt', { when: dateTime(l.closes_at) })}</p>}
          </div>
        </div>
      </section>

      <div className="grid lg:grid-cols-[1fr_24rem] gap-5 items-start">
        {/* Live graph + history (same component for seller and buyer) */}
        <section className="card p-4 sm:p-5 space-y-4 min-w-0">
          <h2 className="text-xl font-bold">{t('graph.title')}</h2>
          <BidGraph bars={bars} basePrice={l.base_price} myId={user?.id} />
          <div>
            <h3 className="font-bold mb-1">{t('history.title')}</h3>
            <BidHistory history={live?.history} myId={user?.id} />
          </div>
        </section>

        <aside className="space-y-4">
          {isOwner ? (
            isActive ? (
              <div className="card p-5 space-y-2">
                <h2 className="text-xl font-bold">{t('listing.ownerLive')}</h2>
                <p className="text-soil-700">{t('listing.ownerCannotBid')}</p>
                <p className="text-soil-700">{t('listing.ownerWhenClosed')}</p>
              </div>
            ) : (
              <SelectionPanel listingId={l.id} status={l.status} onChanged={reload} />
            )
          ) : isActive ? (
            <BidPanel listing={l} live={live} onPlaced={(payload) => setLive(payload)} />
          ) : (
            <div className="card p-5 space-y-2">
              <h2 className="text-xl font-bold">{t('listing.closedTitle')}</h2>
              {!l.my_chat?.open && <p className="text-soil-700">{t('listing.closedBuyer')}</p>}
              {l.my_chat?.open && (
                <Link to={`/chats?listing=${l.id}&buyer=${l.my_chat.buyer_id}`} className="btn-primary w-full">
                  <Icon name="chat" /> {t('chat.withFarmer')}
                </Link>
              )}
              {myBar && <p>{t('bid.yourBid', { amount: perKg(myBar.amount) })} <Link to="/my-bids" className="underline text-leaf-800 font-semibold">{t('user.myBids')}</Link></p>}
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}

function Stat({ label, value, highlight }) {
  return (
    <div className="rounded-xl bg-soil-50 px-3 py-2 min-w-0">
      <dt className="text-xs uppercase tracking-wide text-soil-600">{label}</dt>
      <dd className={`font-bold truncate ${highlight ? 'text-leaf-800 text-lg' : ''}`} title={String(value)}>{value}</dd>
    </div>
  )
}
