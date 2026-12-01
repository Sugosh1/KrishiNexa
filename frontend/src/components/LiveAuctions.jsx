import { Link } from 'react-router-dom'
import { ALL_CROPS_ROW_SIZE, CROP_EMOJI } from '../config.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import CropCard from './CropCard.jsx'
import { EmptyState, ErrorState, Loading } from './ui.jsx'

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
