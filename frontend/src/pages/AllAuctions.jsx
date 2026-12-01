import { useEffect, useState } from 'react'
import { CropRows } from '../components/LiveAuctions.jsx'
import { EmptyState, ErrorState, Loading, PageHeader } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'

/** "View All": search and filters, then one row per crop (Tomato, Onion, ...) for the matching listings. */
export default function AllAuctions() {
  const { config } = useIdentity()
  const [q, setQ] = useState('')
  const [location, setLocation] = useState('')
  const [quality, setQuality] = useState('')
  const [endingSoon, setEndingSoon] = useState(false)
  const [debounced, setDebounced] = useState({ q: '', location: '' })

  useEffect(() => {
    const id = setTimeout(() => setDebounced({ q, location }), 300)
    return () => clearTimeout(id)
  }, [q, location])

  const params = new URLSearchParams({ status: 'active', sort: 'ending' })
  if (debounced.q) params.set('q', debounced.q)
  if (debounced.location) params.set('location', debounced.location)
  if (quality) params.set('quality', quality)
  if (endingSoon) params.set('ending_soon', 'true')
  const { data, loading, error, reload } = useFetch(`/api/listings?${params}`)

  const clear = () => { setQ(''); setLocation(''); setQuality(''); setEndingSoon(false) }

  return (
    <div>
      <PageHeader title={t('auctions.allTitle')} />
      <div className="card p-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-[2fr_2fr_1.5fr_auto_auto] items-end mb-5">
        <label className="block">
          <span className="label">{t('filter.search')}</span>
          <input className="input" type="search" placeholder={t('filter.searchPh')} value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <label className="block">
          <span className="label">{t('filter.location')}</span>
          <input className="input" placeholder={t('filter.locationPh')} value={location} onChange={(e) => setLocation(e.target.value)} />
        </label>
        <label className="block">
          <span className="label">{t('filter.quality')}</span>
          <select className="input" value={quality} onChange={(e) => setQuality(e.target.value)}>
            <option value="">{t('filter.any')}</option>
            {config.quality_grades.map((g) => <option key={g} value={g}>{tName('grade', g)}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2 min-h-[48px] font-semibold cursor-pointer">
          <input type="checkbox" className="w-5 h-5 accent-leaf-700" checked={endingSoon} onChange={(e) => setEndingSoon(e.target.checked)} />
          {t('filter.endingSoon')}
        </label>
        <button className="btn-ghost" onClick={clear}>{t('filter.clear')}</button>
      </div>

      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !data.length ? (
        <EmptyState icon="🔍" title={t('auctions.noMatch')}><button className="btn-outline btn-sm mt-2" onClick={clear}>{t('filter.clear')}</button></EmptyState>
      ) : (
        <>
          <p className="text-soil-600 mb-3">{t('auctions.count', { n: data.length })}</p>
          <CropRows listings={data} />
        </>
      )}
    </div>
  )
}
