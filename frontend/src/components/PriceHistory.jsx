import { useEffect, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import Icon from './Icon.jsx'
import { ErrorState, Loading } from './ui.jsx'

const kg2 = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const perKgOf = (quintal) => (quintal == null ? null : Math.round(quintal) / 100)
/** Quintal price shown per kg, always with 2 decimals: 1690 -> "₹16.90". */
export const fmtKg = (quintal) => (quintal == null ? '—' : `₹${kg2.format(perKgOf(quintal))}`)
/** "Pune, Pune, Maharashtra" -> "Pune, Maharashtra". */
export const placeName = (...parts) => parts.filter(Boolean).filter((p, i, a) => i === 0 || p.toLowerCase() !== a[i - 1].toLowerCase()).join(', ')
export const dayLabel = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })

export function Change({ pct, className = '' }) {
  if (pct == null) return <span className={`text-gray-400 ${className}`}>—</span>
  const up = pct > 0, flat = pct === 0
  return (
    <span className={`inline-flex items-center gap-1 font-semibold tabular-nums ${flat ? 'text-gray-600' : up ? 'text-emerald-700' : 'text-red-700'} ${className}`}>
      {!flat && <Icon name={up ? 'up' : 'down'} className="w-4 h-4" />}
      {up ? '+' : ''}{pct.toFixed(1)}%
    </span>
  )
}

/** Panel with the last 7 days for one crop in one mandi, against the all-India average. */
export default function PriceHistory({ row, onClose }) {
  const q = new URLSearchParams({ crop: row.commodity, state: row.state || '', district: row.district || '', market: row.market })
  const { data, loading, error, reload } = useFetch(`/api/prices/history?${q}`)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  const series = (data?.days || []).map((d) => ({
    label: dayLabel(d.date), market: perKgOf(d.market_price), india: perKgOf(d.india_avg),
  }))
  const place = placeName(row.market, row.district, row.state)

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-gray-900/50 sm:p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={`${row.commodity} ${t('prices.history')}`}
        className="w-full sm:max-w-3xl max-h-[94vh] overflow-y-auto rounded-t-2xl sm:rounded-xl bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-gray-200 px-5 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-gray-500">{t('prices.history')}</p>
            <h2 className="text-xl font-bold text-gray-900">{tName('crop', row.commodity)}{row.variety ? <span className="font-normal text-gray-500"> · {row.variety}</span> : null}</h2>
            <p className="mt-0.5 flex items-center gap-1 text-sm text-gray-600"><Icon name="pin" className="w-4 h-4" /> {place}</p>
          </div>
          <button className="rounded-lg p-2 text-gray-500 hover:bg-gray-100" onClick={onClose} aria-label={t('common.close')}><Icon name="close" /></button>
        </div>

        <div className="px-5 py-4 space-y-5">
          {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : (
            <>
              {data.source === 'sample' && <SampleNote compact />}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-px overflow-hidden rounded-lg border border-gray-200 bg-gray-200">
                <Stat label={t('prices.todayHere')} value={`${fmtKg(row.modal_price)}`} sub={t('prices.perKgShort')} />
                <Stat label={t('prices.weekChangeHere')} value={<Change pct={data.market_change_pct} />} />
                <Stat label={t('prices.weekAvgIndia')} value={fmtKg(data.week_avg_india)} sub={t('prices.perKgShort')} />
                <Stat label={t('prices.weekChangeIndia')} value={<Change pct={data.india_change_pct} />} />
              </div>

              <div className="h-64 -ml-2" aria-label={t('prices.chartAria')}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={series} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid stroke="#e5e7eb" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#6b7280' }} tickLine={false} axisLine={{ stroke: '#d1d5db' }} minTickGap={6} />
                    <YAxis tick={{ fontSize: 12, fill: '#6b7280' }} tickLine={false} axisLine={false} width={56}
                      tickFormatter={(v) => `₹${v}`} domain={['auto', 'auto']} />
                    <Tooltip formatter={(v, n) => [v == null ? '—' : `${fmtKg(v * 100)} ${t('common.perKg')}`, n]} labelStyle={{ fontWeight: 600 }} />
                    <Legend iconType="plainline" wrapperStyle={{ fontSize: 13 }} />
                    <Line type="monotone" dataKey="market" name={row.market} stroke="#2f5e22" strokeWidth={2.5} dot={{ r: 3 }} connectNulls animationDuration={600} />
                    <Line type="monotone" dataKey="india" name={t('prices.indiaAvg')} stroke="#9ca3af" strokeWidth={2} strokeDasharray="5 4" dot={false} connectNulls animationDuration={600} />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              <table className="w-full text-sm tabular-nums">
                <thead><tr className="border-b border-gray-200 text-left text-xs uppercase tracking-wide text-gray-500">
                  <th className="py-2 font-semibold">{t('prices.date')}</th>
                  <th className="py-2 text-right font-semibold">{row.market}</th>
                  <th className="py-2 text-right font-semibold">{t('prices.indiaAvg')}</th>
                </tr></thead>
                <tbody className="divide-y divide-gray-100">
                  {data.days.slice().reverse().map((d) => (
                    <tr key={d.date}>
                      <td className="py-1.5 text-gray-700">{dayLabel(d.date)}</td>
                      <td className="py-1.5 text-right font-medium text-gray-900">{d.market_price == null ? t('prices.noReport') : `${fmtKg(d.market_price)}/kg`}</td>
                      <td className="py-1.5 text-right text-gray-600">{d.india_avg == null ? t('prices.noReport') : `${fmtKg(d.india_avg)}/kg`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

            </>
          )}
        </div>
      </div>
    </div>
  )
}

function Stat({ label, value, sub }) {
  return (
    <div className="bg-white px-3 py-2.5">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-lg font-bold text-gray-900 tabular-nums">{value} {sub && <span className="text-xs font-normal text-gray-500">{sub}</span>}</p>
    </div>
  )
}

export function SampleNote({ reason, compact }) {
  return (
    <div className={`flex gap-3 rounded-lg border border-amber-300 bg-amber-50 ${compact ? 'px-3 py-2' : 'px-4 py-3'}`} role="status">
      <Icon name="info" className="mt-0.5 w-5 h-5 shrink-0 text-amber-700" />
      <div className="text-sm text-amber-900">
        <p className="font-bold uppercase tracking-wide">{t('prices.sampleBanner')}</p>
        {!compact && <p className="mt-0.5">{t('prices.sampleWhy')}</p>}
        {!compact && reason && <p className="mt-0.5 text-amber-800/80">{reason}</p>}
      </div>
    </div>
  )
}

/** Remember the last few search terms (just for the quick chips). */
export function useRecentCrops() {
  const [recent, setRecent] = useState(() => { try { return JSON.parse(localStorage.getItem('kn_recent_crops')) || [] } catch { return [] } })
  const add = (crop) => setRecent((r) => {
    const next = [crop, ...r.filter((c) => c.toLowerCase() !== crop.toLowerCase())].slice(0, 5)
    localStorage.setItem('kn_recent_crops', JSON.stringify(next))
    return next
  })
  return [recent, add]
}
