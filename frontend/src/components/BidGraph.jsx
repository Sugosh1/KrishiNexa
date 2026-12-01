import { useEffect, useRef, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, Tooltip, XAxis, YAxis } from 'recharts'
import { compactRupees, dateTime, kg, perKg, rupees, spamText, spamTone, timeOnly } from '../lib/format.js'
import { t } from '../i18n/index.js'

const TOP = '#e9a21b'
const NORMAL = '#8fc977'
const MINE = '#4a9433'
const BAR_SLOT = 36 // min px per bar; the chart scrolls sideways only when bars would get thinner than this
const Y_AXIS = 52

/**
 * Live bar graph shared by sellers and bidders.
 * One bar per bidder (keyed by bidder_id), ordered by first bid. Bar height = total offer (₹ per kg × kg),
 * so the tallest bar is the top bidder: gold with a crown.
 * Tooltips show name, offer and time of last bid only (never contact details). `spam` (bidder_id -> rate)
 * is passed only on the farmer's own listing: then each bidder's spam rate is shown too.
 */
export default function BidGraph({ bars = [], basePrice, myId, spam }) {
  const wrapRef = useRef(null)
  const [width, setWidth] = useState(0)

  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setWidth(Math.floor(e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [bars.length > 0]) // re-attach when switching between the empty state and the chart

  const topIndex = bars.findIndex((b) => b.is_top)
  const chartWidth = Math.max(width, bars.length * BAR_SLOT + 60)

  // When the chart is wider than the screen, keep the top (gold) bar in view.
  useEffect(() => {
    const el = wrapRef.current
    if (!el || topIndex < 0 || el.scrollWidth <= el.clientWidth) return
    const slot = (chartWidth - Y_AXIS - 16) / bars.length
    el.scrollTo({ left: Y_AXIS + (topIndex + 0.5) * slot - el.clientWidth / 2, behavior: 'smooth' })
  }, [topIndex, bars.length, chartWidth])

  if (!bars.length) {
    return (
      <div ref={wrapRef} className="h-64 flex flex-col items-center justify-center rounded-xl bg-leaf-50 border-2 border-dashed border-leaf-200 text-center p-4">
        <div className="text-4xl" aria-hidden="true">📊</div>
        <p className="font-semibold text-leaf-900 mt-2">{t('graph.empty')}</p>
        {basePrice != null && <p className="text-sm text-soil-600 mt-1">{t('graph.startsAt', { price: perKg(basePrice) })}</p>}
      </div>
    )
  }

  const top = Math.max(...bars.map((b) => b.total))
  const slotPx = (chartWidth - 70) / bars.length
  const tilt = slotPx < 64 // narrow bars: tilt the names so they stay readable
  const maxChars = tilt ? 9 : Math.max(4, Math.floor(slotPx / 6.5))
  const data = bars.map((b) => ({ ...b, short: shortName(b.label, maxChars), spam: spam?.[b.bidder_id] }))
  const yMax = Math.ceil(top * 1.15)

  return (
    <div>
      <div ref={wrapRef} className="overflow-x-auto min-h-[300px]" role="img" aria-label={t('graph.aria', { n: bars.length, top: rupees(top) })}>
        {width > 0 && <BarChart width={chartWidth} height={tilt ? 328 : 300} data={data} margin={{ top: 34, right: 16, left: 0, bottom: 6 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2cfb6" />
          <XAxis dataKey="short" interval={0} tick={{ fontSize: 11, fill: '#5c3e2d' }} tickLine={false} angle={tilt ? -35 : 0} textAnchor={tilt ? 'end' : 'middle'} height={tilt ? 58 : 30} />
          <YAxis domain={[0, yMax]} tickFormatter={compactRupees} tick={{ fontSize: 12, fill: '#5c3e2d' }} width={Y_AXIS} allowDecimals={false} />
          <Tooltip content={<BidTooltip />} cursor={{ fill: 'rgba(74,148,51,0.08)' }} />
          <ReferenceLine y={top} stroke={TOP} strokeDasharray="6 4" strokeWidth={2} ifOverflow="extendDomain" />
          <Bar dataKey="total" radius={[8, 8, 0, 0]} maxBarSize={56} isAnimationActive animationDuration={600}>
            {data.map((b) => (
              <Cell key={b.bidder_id} fill={b.is_top ? TOP : b.bidder_id === myId ? MINE : NORMAL}
                stroke={b.is_top ? '#c98412' : b.bidder_id === myId ? '#2f5e22' : 'none'} strokeWidth={b.is_top || b.bidder_id === myId ? 2 : 0} />
            ))}
            <LabelList dataKey="total" content={(p) => <TopLabel {...p} isTop={data[p.index]?.is_top} />} />
          </Bar>
        </BarChart>}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-soil-700 mt-1">
        <Legend color={TOP} label={t('graph.legendTop')} />
        {myId && bars.some((b) => b.bidder_id === myId && !b.is_top) && <Legend color={MINE} label={t('graph.legendYou')} />}
        <Legend color={NORMAL} label={t('graph.legendOther')} />
      </div>
      <p className="text-sm text-soil-600 mt-1">{t('graph.howRanked')}</p>
      {spam && <SpamTable bars={[...data].sort((a, b) => a.rank - b.rank)} />}
    </div>
  )
}

/** Farmer only: every bidder's offer and spam rate, best offer first. */
function SpamTable({ bars }) {
  return (
    <div className="mt-3 rounded-xl border border-soil-200 overflow-hidden">
      <p className="px-3 py-2 bg-soil-50 font-semibold text-sm">{t('spam.bidderTable')}</p>
      <table className="w-full text-sm">
        <tbody className="divide-y divide-soil-100">
          {bars.map((b) => (
            <tr key={b.bidder_id}>
              <td className="px-3 py-2 font-medium">{b.rank}. {b.label}</td>
              <td className="px-3 py-2 text-right whitespace-nowrap">{rupees(b.amount)} × {kg(b.quantity_kg)}</td>
              <td className="px-3 py-2 text-right"><SpamChip spam={b.spam} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="px-3 py-2 text-xs text-soil-600 bg-soil-50">{t('spam.explainBidder')}</p>
    </div>
  )
}

export function SpamChip({ spam, prefix }) {
  const text = spamText(spam)
  return (
    <span className={`chip whitespace-nowrap ${spamTone(spam)}`} title={spam ? t('spam.counts', { c: spam.cancelled, n: spam.total }) : ''}>
      {prefix && `${prefix} `}{text ?? t('spam.new')}
    </span>
  )
}

/** Fit a bidder name under its bar: "Ravi Kumar (2)" -> "Ravi K. (2)" -> "Ravi(2)" -> "Rav…". */
function shortName(label, max) {
  if (label.length <= max) return label
  const [, base, suffix = ''] = label.match(/^(.*?)( \(\d+\))?$/)
  const parts = base.split(' ')
  const initial = parts.length > 1 ? `${parts[0]} ${parts[1][0]}.${suffix}` : null
  if (initial && initial.length <= max) return initial
  const first = parts[0] + suffix.trim()
  if (first.length <= max) return first
  return `${label.slice(0, max - 1)}…`
}

function TopLabel({ x, y, width, value, isTop }) {
  return (
    <g>
      <text x={x + width / 2} y={y - 8} textAnchor="middle" fontSize={12} fontWeight={700} fill="#4d3528">{compactRupees(value)}</text>
      {isTop && <text x={x + width / 2} y={y - 22} textAnchor="middle" fontSize={14}>👑</text>}
    </g>
  )
}

function BidTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const b = payload[0].payload
  return (
    <div className="rounded-xl bg-white shadow-lg border border-soil-200 px-3 py-2 text-sm">
      <p className="font-bold text-soil-900">{b.label} {b.is_top && <span className="text-harvest-600">· {t('graph.topBid')}</span>}</p>
      <p>{t('graph.tipBid')}: <b>{perKg(b.amount)}</b> × <b>{kg(b.quantity_kg)}</b></p>
      <p>{t('graph.tipTotal')}: <b>{rupees(b.total)}</b></p>
      {b.spam !== undefined && <p>{t('spam.label')}: <SpamChip spam={b.spam} /></p>}
      <p className="text-soil-600">{t('graph.tipLast')}: {dateTime(b.last_bid_at)}</p>
    </div>
  )
}

function Legend({ color, label }) {
  return <span className="inline-flex items-center gap-1.5"><span className="inline-block w-3 h-3 rounded-sm" style={{ background: color }} />{label}</span>
}

export function BidHistory({ history = [], myId }) {
  if (!history.length) return <p className="text-soil-600 text-sm">{t('history.empty')}</p>
  return (
    <ol className="divide-y divide-soil-100 max-h-72 overflow-y-auto" aria-label={t('history.title')}>
      {history.map((h) => (
        <li key={h.id} className={`flex items-center justify-between gap-3 py-2 text-sm ${h.withdrawn ? 'text-soil-500' : ''}`}>
          <span className="truncate font-medium">{h.name}{h.bidder_id === myId && <span className="text-leaf-700"> ({t('common.you')})</span>}
            {h.withdrawn && <span className="chip bg-gray-200 text-gray-700 ml-1">{t('history.withdrawn')}</span>}</span>
          <span className={`whitespace-nowrap text-right ${h.withdrawn ? 'line-through' : ''}`}>
            <b className={h.withdrawn ? '' : 'text-leaf-800'}>{rupees(h.amount)}</b> × {kg(h.quantity_kg)}
            <span className="block text-xs text-soil-600">= {rupees(h.total)}</span>
          </span>
          <span className="text-soil-600 whitespace-nowrap">{timeOnly(h.created_at)}</span>
        </li>
      ))}
    </ol>
  )
}
