import { Link } from 'react-router-dom'
import { ALL_CROPS_ROW_SIZE, CROP_EMOJI } from '../config.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import CropCard from './CropCard.jsx'
import { kg, perKg, rupees } from '../lib/format.js'
import { EmptyState, ErrorState, Loading, StatusPill } from './ui.jsx'

/** Home page: only the "All Crops" row (a few cards) with a View All button. Crop rows live on View All. */
export default function LiveAuctions() {
  const { data, loading, error, reload } = useFetch('/api/listings?status=active&sort=ending')

  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.length) return <EmptyState title={t('auctions.empty')}>{t('auctions.emptyHint')}</EmptyState>

  return (
    <Row title={`🌾 ${t('auctions.allCrops')}`} count={data.length}
      action={<Link to="/auctions" className="btn-outline btn-sm">{t('auctions.viewAll')} →</Link>}>
      {data.slice(0, ALL_CROPS_ROW_SIZE).map((l) => <CropCard key={l.id} listing={l} />)}
    </Row>
  )
}

/** Home page, under All Crops: the signed-in person's bids (newest first), with a link to all of them. */
export function MyBidsRow() {
  const { user, openSignIn } = useIdentity()
  const { data, loading, error, reload } = useFetch(user ? '/api/bids/mine' : null, [user?.id])
  const title = `🧾 ${t('nav.myBids')}`
  if (!user) {
    return (
      <div className="card p-5 flex flex-wrap items-center justify-between gap-3">
        <div><h3 className="text-xl font-bold text-soil-900">{title}</h3><p className="text-soil-700">{t('home.myBidsSignIn')}</p></div>
        <button className="btn-outline" onClick={openSignIn}>{t('user.signIn')}</button>
      </div>
    )
  }
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (loading || !data) return <Loading />  // also the moment right after signing in, before the first fetch starts
  if (!data.length) return <EmptyState icon="🧾" title={t('myBids.empty')}>{t('home.myBidsEmptyHint')}</EmptyState>
  return (
    <Row title={title} count={data.length} action={<Link to="/my-bids" className="btn-outline btn-sm">{t('home.seeAllBids')} →</Link>}>
      {data.slice(0, ALL_CROPS_ROW_SIZE).map((b) => (
        <div key={b.id} className="w-[min(18rem,80vw)] space-y-1.5">
          <div className="flex items-center justify-between gap-2 px-1 text-sm">
            <StatusPill status={b.payment_status || b.my_status} label={b.payment_status ? t(`escrow.status.${b.payment_status}`) : undefined} />
            <span className="text-right">{perKg(b.my_top_bid)} × {kg(b.my_quantity_kg)} = <b>{rupees(b.my_total)}</b></span>
          </div>
          <CropCard listing={b} className="w-full" />
        </div>
      ))}
    </Row>
  )
}

/** One horizontally scrollable row per crop: common crops in their usual order, then custom crops A-Z. */
export function CropRows({ listings }) {
  const { config } = useIdentity()
  const groups = new Map()
  listings.forEach((l) => { if (!groups.has(l.crop_name)) groups.set(l.crop_name, []); groups.get(l.crop_name).push(l) })
  const order = (c) => { const i = config.crops.indexOf(c); return i === -1 ? 100 : i }
  const crops = [...groups.keys()].sort((a, b) => order(a) - order(b) || a.localeCompare(b))
  return crops.map((crop) => (
    <Row key={crop} title={`${CROP_EMOJI[crop] || '🌿'} ${tName('crop', crop)}`} count={groups.get(crop).length}>
      {groups.get(crop).map((l) => <CropCard key={l.id} listing={l} />)}
    </Row>
  ))
}

function Row({ title, count, action, children }) {
  return (
    <div className="mb-7">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-xl font-bold text-soil-900">{title} <span className="text-soil-500 font-medium text-base">({count})</span></h3>
        {action}
      </div>
      <div className="scroll-row">{children}</div>
    </div>
  )
}
