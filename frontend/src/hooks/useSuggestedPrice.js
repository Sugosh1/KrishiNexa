import { useEffect, useState } from 'react'
import { api } from '../api.js'

/**
 * Suggested base price for the Sell form: today's average mandi (Agmarknet) price of the crop across the
 * farmer's state, in ₹ per kg (GET /api/prices/suggest). Waits until typing pauses before asking.
 */
export function useSuggestedPrice(cropName, location) {
  const [state, setState] = useState({ loading: false, data: null })
  useEffect(() => {
    const crop = (cropName || '').trim()
    if (crop.length < 2) { setState({ loading: false, data: null }); return }
    let alive = true
    setState((s) => ({ ...s, loading: true }))
    const timer = setTimeout(() => {
      const q = new URLSearchParams({ crop, location: location || '' })
      api(`/api/prices/suggest?${q}`)
        .then((data) => alive && setState({ loading: false, data }))
        .catch(() => alive && setState({ loading: false, data: null }))
    }, 400)
    return () => { alive = false; clearTimeout(timer) }
  }, [cropName, location])
  return state
}
