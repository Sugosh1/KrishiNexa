import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api } from '../api.js'
import BidGraph, { BidHistory, SpamChip } from '../components/BidGraph.jsx'
import BidPanel from '../components/BidPanel.jsx'
import Countdown from '../components/Countdown.jsx'
import EscrowPanel from '../components/EscrowPanel.jsx'
import Icon from '../components/Icon.jsx'
import InvoiceButton from '../components/InvoiceButton.jsx'
import SelectionPanel from '../components/SelectionPanel.jsx'
import { ErrorState, Loading, Modal, Notice, QualityBadge, Spinner, StatusPill } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useLiveListing } from '../hooks/useLiveListing.js'
import { t, tName } from '../i18n/index.js'
import { dateTime, kg, perKg, rupees } from '../lib/format.js'

/** The farmer's view only: spam rate of every bidder, reloaded when someone new bids. */
function useBidderSpam(listingId, enabled, bars) {
  const [spam, setSpam] = useState(null)
  const ids = bars.map((b) => b.bidder_id).sort().join(',')
  useEffect(() => {
    if (!enabled) { setSpam(null); return }
    api(`/api/listings/${listingId}/bidder-spam`).then(setSpam).catch(() => setSpam(null))
  }, [listingId, enabled, ids])
  return spam
}

/** The chosen buyer's escrow payment (404 = not my deal). Reloaded whenever the live listing changes. */
function useMyPayment(listingId, enabled, live) {
  const [payment, setPayment] = useState(null)
  const load = () => api(`/api/listings/${listingId}/payment`).then(setPayment).catch(() => setPayment(null))
  useEffect(() => { if (enabled) load(); else setPayment(null) }, [listingId, enabled, live]) // eslint-disable-line react-hooks/exhaustive-deps
  return [payment, setPayment]
}

/** One page for both roles: the seller's live view of their own listing, and the buyer's bidding page. */
export default function ListingPage() {
  const { id } = useParams()
  const { state } = useLocation()
  const { user, refreshMe } = useIdentity()
  const { listing, live, setLive, loading, error, reload, mode } = useLiveListing(id)
  const spam = useBidderSpam(id, Boolean(listing?.is_owner), live?.bars || [])
  const [payment, setPayment] = useMyPayment(id, Boolean(user && listing?.my_chat?.open), live) // only the chosen buyer has a payment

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
      {l.parent_id && <Notice>🔁 {t('listing.isRemainder')} <Link to={`/listings/${l.parent_id}`} className="underline font-semibold">{t('listing.seeFirstSale')}</Link></Notice>}
      {l.status === 'sold' && l.sold_kg != null && l.sold_kg < l.quantity_kg && (
        <Notice kind="success">✅ {t('listing.soldPart', { sold: kg(l.sold_kg), all: kg(l.quantity_kg) })}{' '}
          {l.remainder_id && <Link to={`/listings/${l.remainder_id}`} className="underline font-semibold">{t('listing.seeRemainder', { qty: kg(l.quantity_kg - l.sold_kg) })}</Link>}
        </Notice>
      )}

      {/* Details */}
      <section className="card p-4 sm:p-5 grid sm:grid-cols-[13rem_1fr] gap-5">
        <div>
          <img src={l.photo_url} alt={l.crop_name} className="w-full aspect-square object-cover rounded-2xl bg-soil-100" />
          <h1 className="text-2xl font-extrabold text-leaf-900 text-center mt-2">{tName('crop', l.crop_name)}</h1>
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
            <Stat label={t('card.topOffer')} value={live?.top_offer ? rupees(live.top_offer.total) : t('card.noBids')}
              sub={live?.top_offer && `${perKg(live.top_offer.amount)} × ${kg(live.top_offer.quantity_kg)}`} highlight />
            <Stat label={t('card.qty')} value={kg(l.quantity_kg)} />
            <Stat label={t('listing.bidders')} value={live?.bidder_count ?? 0} />
            <Stat label={t('listing.location')} value={l.location} />
            <div className="rounded-xl bg-soil-50 px-3 py-2 min-w-0">
              <dt className="text-xs uppercase tracking-wide text-soil-600">{t('spam.farmerLabel')}</dt>
              <dd className="pt-0.5"><SpamChip spam={l.farmer_spam} /></dd>
            </div>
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
          <BidGraph bars={bars} basePrice={l.base_price} myId={user?.id} spam={isOwner ? spam || {} : undefined} />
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
                {bars.length > 0 && <AcceptNow listing={l} top={bars.find((b) => b.is_top)} onDone={reload} />}
                <CancelListing listing={l} hasBids={bars.length > 0} onDone={() => { reload(); refreshMe() }} />
              </div>
            ) : (
              <>
                <SelectionPanel listingId={l.id} status={l.status} onChanged={reload} />
                {l.can_invoice && <InvoiceButton listingId={l.id} className="btn-primary w-full" />}
                {l.status === 'closed' && bars.length > 0 && (
                  <div className="card p-4"><CancelListing listing={l} hasBids onDone={() => { reload(); refreshMe() }} /></div>
                )}
              </>
            )
          ) : isActive ? (
            <BidPanel listing={l} live={live} onPlaced={(payload) => setLive(payload)} onWithdrawn={reload} />
          ) : (
            <>
            {payment && <EscrowPanel payment={payment} listingId={l.id} onChanged={(p) => { setPayment(p); reload() }} />}
            <div className="card p-5 space-y-2">
              <h2 className="text-xl font-bold">{t('listing.closedTitle')}</h2>
              {!l.my_chat?.open && <p className="text-soil-700">{t('listing.closedBuyer')}</p>}
              {l.my_chat?.open && (
                <Link to={`/chats?listing=${l.id}&buyer=${l.my_chat.buyer_id}`} className="btn-primary w-full">
                  <Icon name="chat" /> {t('chat.withFarmer')}
                </Link>
              )}
              {myBar && <p>{t('bid.yourOffer', { amount: perKg(myBar.amount), qty: kg(myBar.quantity_kg), total: rupees(myBar.total) })} <Link to="/my-bids" className="underline text-leaf-800 font-semibold">{t('user.myBids')}</Link></p>}
              {l.can_invoice && <InvoiceButton listingId={l.id} className="btn-outline w-full" />}
            </div>
            </>
          )}
        </aside>
      </div>
    </div>
  )
}

function Stat({ label, value, highlight, sub: small }) {
  return (
    <div className="rounded-xl bg-soil-50 px-3 py-2 min-w-0">
      <dt className="text-xs uppercase tracking-wide text-soil-600">{label}</dt>
      <dd className={`font-bold truncate ${highlight ? 'text-leaf-800 text-lg' : ''}`} title={String(value)}>{value}</dd>
      {small && <dd className="text-xs text-soil-600 truncate">{small}</dd>}
    </div>
  )
}

/** Farmer: cancel before choosing a buyer. With bids it counts towards the farmer's spam rate, so ask first. */
function CancelListing({ listing, hasBids, onDone }) {
  const [ask, setAsk] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const cancel = async () => {
    setBusy(true); setError(null)
    try { await api(`/api/listings/${listing.id}/cancel`, { method: 'POST' }); onDone?.() } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  if (!ask) return <button className="btn-ghost btn-sm text-red-700 w-full" onClick={() => setAsk(true)}>✖ {t('listing.cancel')}</button>
  return (
    <div className="rounded-xl border-2 border-red-200 bg-red-50 p-3 space-y-2">
      <p className="font-semibold text-red-800">{t('listing.cancelAsk')}</p>
      <p className="text-sm text-red-800">{hasBids ? t('listing.cancelWarnBids') : t('listing.cancelWarn')}</p>
      {error && <p className="field-error">{error}</p>}
      <div className="flex gap-2">
        <button className="rounded-xl px-3 py-2 font-semibold bg-red-700 text-white hover:bg-red-800" onClick={cancel} disabled={busy} data-confirm="cancel this listing">
          {busy && <Spinner className="h-4 w-4 text-white" />} {t('listing.cancelYes')}
        </button>
        <button className="btn-outline btn-sm" onClick={() => setAsk(false)}>{t('listing.cancelNo')}</button>
      </div>
    </div>
  )
}

/** Farmer, during live bidding: accept the current top offer now. Bidding ends and the deal starts at once. */
function AcceptNow({ listing, top, onDone }) {
  const [ask, setAsk] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const accept = async () => {
    setBusy(true); setError(null)
    try { await api(`/api/listings/${listing.id}/selection/accept-now`, { method: 'POST' }); setAsk(false); onDone?.() } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="pt-1">
      <button className="btn-primary w-full" onClick={() => setAsk(true)}>🤝 {t('accept.button')}</button>
      <Modal open={ask} onClose={() => setAsk(false)} title={t('accept.title')}>
        {top && <p className="text-lg font-bold">{top.label}: {perKg(top.amount)} × {kg(top.quantity_kg)} = {rupees(top.total)}</p>}
        <p className="mt-2 text-soil-700">{t('accept.body')}</p>
        {error && <Notice kind="error">{error}</Notice>}
        <div className="flex gap-3 justify-end mt-5">
          <button className="btn-ghost" onClick={() => setAsk(false)}>{t('common.cancel')}</button>
          <button className="btn-primary" onClick={accept} disabled={busy} data-confirm="accept the current deal and end bidding">
            {busy && <Spinner className="h-5 w-5 text-white" />} {t('accept.yes')}
          </button>
        </div>
      </Modal>
    </div>
  )
}
