import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'

/** Re-renders every `ms` so countdowns stay current. */
export function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), ms)
    return () => clearInterval(t)
  }, [ms])
  return now
}

// Data fetched ahead of time (e.g. crop prices as soon as the site opens), kept for a few minutes.
const PREFETCH_MS = 10 * 60_000
const prefetched = new Map() // path -> { at, promise, data }

/** Start loading `path` now so the page that needs it opens instantly. Safe to call many times. */
export function prefetch(path) {
  const hit = prefetched.get(path)
  if (hit && Date.now() - hit.at < PREFETCH_MS) return hit.promise
  const entry = { at: Date.now(), data: undefined }
  entry.promise = api(path).then((d) => { entry.data = d; return d }).catch((e) => { prefetched.delete(path); throw e })
  prefetched.set(path, entry)
  return entry.promise
}

const fresh = (path) => {
  const hit = path && prefetched.get(path)
  return hit && Date.now() - hit.at < PREFETCH_MS ? hit : null
}

/** Simple GET hook with loading / error / reload. Pass null to skip. Uses prefetched data when there is any. */
export function useFetch(path, deps = []) {
  const [data, setData] = useState(() => fresh(path)?.data ?? null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(path) && fresh(path)?.data === undefined)

  const load = useCallback(async (force) => {
    if (!path) return
    const hit = force === true ? null : fresh(path)
    if (hit?.data !== undefined) { setData(hit.data); setLoading(false); setError(null); return }
    setLoading(true)
    try {
      setData(await (hit ? hit.promise : api(path)))
      setError(null)
    } catch (e) {
      setError(e)
    } finally {
      setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps])

  useEffect(() => { load() }, [load])
  const reload = useCallback(() => load(true), [load])
  return { data, setData, error, loading, reload }
}
