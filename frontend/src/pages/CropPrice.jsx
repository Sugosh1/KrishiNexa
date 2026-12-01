import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import Icon from '../components/Icon.jsx'
import PriceHistory, { SampleNote, fmtKg, useRecentCrops } from '../components/PriceHistory.jsx'
import { ErrorState, Loading } from '../components/ui.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import { rupees, timeOnly } from '../lib/format.js'

const POPULAR = ['Tomato', 'Onion', 'Potato', 'Banana', 'Green Chilli', 'Maize']

/**
 * Crop Price: today's mandi prices.
 *  - no search: any state (Karnataka first), a table per district
 *  - search:    one crop across every state of India, a table per state
 * Clicking any row opens the 7-day history for that mandi. Prices are published per quintal.
 */
export default function CropPrice() {
  const [params, setParams] = useSearchParams()
  const crop = params.get('crop') || ''
  const state = params.get('state') || ''
  const [selected, setSelected] = useState(null) // the row whose history is open
  const [recent, addRecent] = useRecentCrops()

  const search = (name) => {
    const v = name.trim()
    if (!v) { setParams({}); return }
    addRecent(v)
    setParams({ crop: v })
  }

  return (
    <div className="text-gray-900">
      <header className="mb-5 border-b border-gray-200 pb-5">
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">{t('prices.title')}</h1>
        <p className="mt-1 text-gray-600">{t('prices.subtitle')}</p>
        <SearchBar initial={crop} onSearch={search} />
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span className="text-gray-500">{recent.length ? t('prices.recent') : t('prices.popular')}</span>
          {(recent.length ? recent : POPULAR).map((c) => (
            <button key={c} onClick={() => search(c)}
              className={`rounded-full border px-3 py-1 font-medium ${c.toLowerCase() === crop.toLowerCase() ? 'border-leaf-700 bg-leaf-700 text-white' : 'border-gray-300 bg-white text-gray-700 hover:border-gray-400'}`}>
              {c}
            </button>
          ))}
          {crop && <button className="ml-1 text-gray-600 underline" onClick={() => search('')}>{t('prices.clear')}</button>}
        </div>
      </header>

      {crop ? <CropAcrossIndia key={crop} crop={crop} onPick={setSelected} />
        : <StateView key={state} state={state} onState={(v) => setParams({ state: v })} onPick={setSelected} />}

      {selected && <PriceHistory row={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}

function SearchBar({ initial, onSearch }) {
  const [value, setValue] = useState(initial)
  const { data } = useFetch('/api/prices/commodities')
  return (
    <form className="mt-4 flex max-w-2xl gap-2" role="search" onSubmit={(e) => { e.preventDefault(); onSearch(value) }}>
      <label className="relative flex-1">
        <span className="sr-only">{t('prices.searchLabel')}</span>
        <Icon name="search" className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
        <input type="search" list="kn-commodities" value={value} onChange={(e) => setValue(e.target.value)}
          placeholder={t('prices.searchPh')}
          className="w-full rounded-lg border border-gray-300 bg-white py-3 pl-11 pr-3 text-base shadow-sm focus:border-leaf-600 focus:outline-none focus:ring-2 focus:ring-leaf-600/20" />
        <datalist id="kn-commodities">{(data?.commodities || []).map((c) => <option key={c} value={c} />)}</datalist>
      </label>
      <button className="rounded-lg bg-leaf-700 px-5 font-semibold text-white hover:bg-leaf-800">{t('prices.searchButton')}</button>
    </form>
  )
}

function Status({ data }) {
  if (data.source === 'sample') return <div className="mb-5"><SampleNote reason={data.reason} /></div>
  return (
    <p className="mb-5 flex items-center gap-2 text-sm text-gray-600">
      <span className="inline-block h-2 w-2 rounded-full bg-emerald-600" aria-hidden="true" />
      {t('prices.liveNote', { time: timeOnly(new Date(data.fetched_at * 1000).toISOString()) })}
    </p>
  )
}

function Filter({ id, label, all, value, options, onChange }) {
  return (
    <label htmlFor={id} className="flex items-center gap-2 text-sm text-gray-700">
      <span className="font-medium">{label}</span>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}
        className="rounded-lg border border-gray-300 bg-white py-2 pl-3 pr-8 text-sm focus:border-leaf-600 focus:outline-none focus:ring-2 focus:ring-leaf-600/20">
        {all && <option value="">{all}</option>}
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </label>
  )
}

/**
 * Plain price table. `cols` are the place/crop columns; the first one is the main text on phones,
 * the rest are shown under it in small print so the table never needs sideways scrolling.
 * Variety is shown only where a mandi reports the same crop more than once (to tell the rows apart).
 */
function PriceTable({ rows, cols, onPick }) {
  const show = (r, key) => (key === 'commodity' ? tName('crop', r[key]) : r[key])
  const same = (r) => cols.map((c) => r[c.key]).join('|')
  const count = rows.reduce((m, r) => m.set(same(r), (m.get(same(r)) || 0) + 1), new Map())
  const [main, ...rest] = cols
  return (
    <div className="overflow-hidden rounded-lg border border-gray-200 bg-white">
      <table className="w-full table-fixed text-sm tabular-nums">
        <thead className="bg-gray-50">
          <tr className="border-b border-gray-200 text-left text-xs uppercase tracking-wide text-gray-500">
            {cols.map((c, i) => <th key={c.key} className={`px-4 py-2.5 font-semibold ${i ? 'hidden sm:table-cell' : ''}`}>{c.label}</th>)}
            <th className="w-24 px-4 py-2.5 text-right font-semibold sm:w-36">{t('prices.colKg')}</th>
            <th className="w-28 px-4 py-2.5 text-right font-semibold sm:w-40">{t('prices.colQuintal')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {rows.map((r, i) => {
            const variety = count.get(same(r)) > 1 && r.variety
            return (
              <tr key={`${same(r)}-${r.variety}-${i}`} tabIndex={0} className="cursor-pointer hover:bg-leaf-50 focus:bg-leaf-50 focus:outline-none"
                onClick={() => onPick(r)} onKeyDown={(e) => e.key === 'Enter' && onPick(r)}
                aria-label={t('prices.openHistory', { market: r.market })}>
                <td className="px-4 py-2.5 break-words sm:truncate">
                  <span className="font-medium">{show(r, main.key)}</span>
                  {variety && <span className="text-gray-500"> ({variety})</span>}
                  <span className="block text-xs text-gray-500 sm:hidden">{rest.map((c) => show(r, c.key)).join(' · ')}</span>
                </td>
                {rest.map((c) => <td key={c.key} className="hidden px-4 py-2.5 text-gray-700 sm:table-cell">{show(r, c.key)}</td>)}
                <td className="px-4 py-2.5 text-right font-semibold">{fmtKg(r.modal_price)}</td>
                <td className="px-4 py-2.5 text-right text-gray-700">{rupees(r.modal_price)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

// ------------------------------------------------------------------ default: one state, by district

function StateView({ state, onState, onPick }) {
  const { data, loading, error, reload } = useFetch(`/api/prices${state ? `?state=${encodeURIComponent(state)}` : ''}`)
  const [district, setDistrict] = useState('')
  if (loading) return <Loading label={t('prices.loading')} />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const districts = data.districts.filter((d) => !district || d.district === district)
  const cols = [
    { key: 'commodity', label: t('prices.colCrop') },
    { key: 'market', label: t('prices.colMarket') },
  ]
  return (
    <>
      <Status data={data} />
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold">{t('prices.stateHeading', { state: data.state })}</h2>
        <div className="flex flex-wrap gap-3">
          <Filter id="kn-state" label={t('prices.colState')} value={data.state} options={data.states} onChange={onState} />
          <Filter id="kn-district" label={t('prices.colDistrict')} all={t('prices.allDistricts')} value={district}
            options={data.districts.map((d) => d.district)} onChange={setDistrict} />
        </div>
      </div>
      {!districts.length ? <p className="text-gray-600">{t('prices.empty')}</p> : (
        <div className="space-y-6">
          {districts.map((d) => (
            <section key={d.district}>
              <h3 className="mb-2 flex items-baseline gap-2 font-semibold">
                {d.district} <span className="text-sm font-normal text-gray-500">{t('prices.nPrices', { n: d.crops.length })}</span>
              </h3>
              <PriceTable rows={d.crops.map((c) => ({ ...c, district: d.district, state: data.state }))} cols={cols} onPick={onPick} />
            </section>
          ))}
        </div>
      )}
      <p className="mt-4 text-xs text-gray-500">{t('prices.tableHint')}</p>
      {data.source === 'live' && <p className="mt-1 text-xs text-gray-500">{t('prices.source')}</p>}
    </>
  )
}

// ------------------------------------------------------------------ search: one crop in every state

function CropAcrossIndia({ crop, onPick }) {
  const { data, loading, error, reload } = useFetch(`/api/prices/search?crop=${encodeURIComponent(crop)}`)
  const [state, setState] = useState('')

  if (loading) return <Loading label={t('prices.searching', { crop })} />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const s = data.summary
  if (!s.markets) {
    return (
      <>
        <Status data={data} />
        <div className="rounded-lg border border-gray-200 bg-white p-8 text-center">
          <p className="text-lg font-semibold">{t('prices.noResults', { crop: tName('crop', data.crop) })}</p>
          <p className="mt-1 text-gray-600">{t('prices.noResultsHint')}</p>
        </div>
      </>
    )
  }
  const cols = [
    { key: 'market', label: t('prices.colMarket') },
    { key: 'district', label: t('prices.colDistrict') },
  ]

  return (
    <>
      <Status data={data} />
      <div className="mb-6 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xl font-bold">{t('prices.cropHeading', { crop: tName('crop', data.crop) })}</h2>
        <p className="text-sm text-gray-600">{t('prices.reporting', { markets: s.markets, states: s.states })}</p>
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-lg font-semibold">{t('prices.byState')}</h3>
        <Filter id="kn-state" label={t('prices.colState')} all={t('prices.allStates')} value={state}
          options={data.states.map((x) => x.state)} onChange={setState} />
      </div>

      <div className="space-y-6">
        {data.states.filter((st) => !state || st.state === state).map((st) => (
          <section key={st.state}>
            <h4 className="mb-2 font-semibold">{st.state}</h4>
            <PriceTable rows={st.districts.flatMap((d) => d.rows)} cols={cols} onPick={onPick} />
          </section>
        ))}
      </div>
      <p className="mt-4 text-xs text-gray-500">{t('prices.tableHint')}</p>
      {data.source === 'live' && <p className="mt-1 text-xs text-gray-500">{t('prices.source')}</p>}
    </>
  )
}
