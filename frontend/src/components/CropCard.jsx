import { Link } from 'react-router-dom'
import Countdown from './Countdown.jsx'
import { QualityBadge, StatusPill } from './ui.jsx'
import { kg, perKg, rupees, spamText, spamTone } from '../lib/format.js'
import { t, tName } from '../i18n/index.js'

/** Horizontal crop card: photo + crop name on the left, details stacked on the right. */
export default function CropCard({ listing, className = 'w-[20.5rem] sm:w-[22rem]', extra }) {
  const l = listing
  return (
    <Link to={`/listings/${l.id}`}
      className={`card flex gap-3 p-3 hover:shadow-md hover:border-leaf-300 transition focus:outline-none ${className}`}
      aria-label={`${l.crop_name} by ${l.farmer_name}`}>
      <div className="w-24 sm:w-32 shrink-0 flex flex-col">
        <img src={l.photo_url} alt={l.crop_name} loading="lazy"
          className="w-full aspect-square object-cover rounded-xl bg-soil-100" />
        <p className="mt-1.5 text-center font-bold text-leaf-900 leading-tight break-words">{tName('crop', l.crop_name)}</p>
      </div>
      <dl className="min-w-0 flex-1 text-sm space-y-0.5">
        <div className="flex items-center justify-between gap-1 min-w-0">
          <span className="font-semibold text-soil-900 truncate" title={l.farmer_name}>👤 {l.farmer_name}</span>
          <span className={`chip shrink-0 text-xs px-2 py-0.5 ${spamTone(l.farmer_spam)}`} title={t('spam.farmerLabel')}>
            {t('spam.short')} {spamText(l.farmer_spam) ?? t('spam.new')}
          </span>
        </div>
        <Row label={t('card.base')} value={perKg(l.base_price)} />
        <Row label={t('card.topOffer')} value={l.top_offer ? rupees(l.top_offer.total) : t('card.noBids')} strong={Boolean(l.top_offer)} />
        {l.top_offer && <div className="text-right text-xs text-soil-600 -mt-0.5">{rupees(l.top_offer.amount)} × {kg(l.top_offer.quantity_kg)}</div>}
        <Row label={t('card.qty')} value={kg(l.quantity_kg)} />
        <div className="truncate text-soil-700" title={l.location}>📍 {l.location}</div>
        <div className="pt-0.5">
          {l.status === 'active' ? <Countdown closesAt={l.closes_at} compact /> : <StatusPill status={l.status} />}
        </div>
        {(l.quality_grade || extra) && (
          <div className="flex flex-wrap gap-1.5 pt-1"><QualityBadge grade={l.quality_grade} />{extra}</div>
        )}
      </dl>
    </Link>
  )
}

function Row({ label, value, strong }) {
  return (
    <div className="flex justify-between gap-2 min-w-0">
      <dt className="text-soil-600 truncate">{label}</dt>
      <dd className={`text-right whitespace-nowrap ${strong ? 'font-bold text-leaf-800' : 'font-medium'}`}>{value}</dd>
    </div>
  )
}
