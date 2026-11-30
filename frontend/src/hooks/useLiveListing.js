import { useCallback, useEffect, useRef, useState } from 'react'
import { api, wsUrl } from '../api.js'
import { POLL_FALLBACK_MS } from '../config.js'

/**
 * Listing detail + live bid data.
 * Uses a WebSocket for instant pushes; if it cannot connect, polls every few seconds instead.
 */
export function useLiveListing(id) {
  const [listing, setListing] = useState(null)
  const [live, setLive] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [mode, setMode] = useState('connecting') // live | polling | connecting
  const pollRef = useRef(null)
  const lastStatus = useRef(null)

  // Tell the notification bell when the listing changes state (e.g. bidding just closed).
  useEffect(() => {
    const status = live?.status
    if (status && lastStatus.current && status !== lastStatus.current) window.dispatchEvent(new Event('kn:listing-status'))
    if (status) lastStatus.current = status
  }, [live?.status])

  const reload = useCallback(async () => {
    try {
      const data = await api(`/api/listings/${id}`)
      setListing(data)
      setLive(data.live)
      setError(null)
      return data
    } catch (e) {
      setError(e)
      return null
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    setLoading(true)
    reload()
  }, [reload])

  // Reload when the user logs in/out (owner view vs bidder view changes).
  useEffect(() => {
    const fn = () => reload()
    window.addEventListener('kn:identified', fn)
    return () => window.removeEventListener('kn:identified', fn)
  }, [reload])

  useEffect(() => {
    let ws
    let closedByUs = false
    let ping
    let retry

    const startPolling = () => {
      setMode('polling')
      if (!pollRef.current) pollRef.current = setInterval(reload, POLL_FALLBACK_MS)
    }
    const stopPolling = () => { clearInterval(pollRef.current); pollRef.current = null }

    const connect = () => {
      try { ws = new WebSocket(wsUrl(`/api/ws/listings/${id}`)) } catch { startPolling(); return }
      ws.onopen = () => {
        setMode('live')
        stopPolling()
        ping = setInterval(() => ws.readyState === 1 && ws.send('ping'), 25000)
      }
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data)
          if (msg.type === 'update') {
            setLive(msg)
            setListing((l) => (l ? { ...l, status: msg.status, top_bid: msg.top_bid, bidder_count: msg.bidder_count } : l))
          }
        } catch { /* ignore bad frames */ }
      }
      ws.onclose = () => {
        clearInterval(ping)
        if (closedByUs) return
        startPolling()
        retry = setTimeout(connect, 10000) // try to get back to live mode
      }
      ws.onerror = () => ws.close()
    }
    connect()
    return () => {
      closedByUs = true
      clearInterval(ping)
      clearTimeout(retry)
      stopPolling()
      ws?.close()
    }
  }, [id, reload])

  return { listing, live, setLive, loading, error, reload, mode }
}
