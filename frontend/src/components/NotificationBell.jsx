import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { NOTIFICATION_POLL_MS } from '../config.js'
import { dateTime } from '../lib/format.js'
import { t } from '../i18n/index.js'
import { Spinner } from './ui.jsx'

export default function NotificationBell() {
  const [data, setData] = useState({ unread: 0, items: [] })
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const box = useRef(null)
  const navigate = useNavigate()

  const load = useCallback(async () => {
    try { setData(await api('/api/notifications')); setError(null) } catch (e) { setError(e) } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    load()
    const id = setInterval(load, NOTIFICATION_POLL_MS)
    // A listing changed state (closed, buyer chosen, ...): new notifications are likely, fetch now.
    window.addEventListener('kn:listing-status', load)
    return () => { clearInterval(id); window.removeEventListener('kn:listing-status', load) }
  }, [load])

  useEffect(() => {
    if (!open) return
    const onDown = (e) => box.current && !box.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open])

  const openItem = async (n) => {
    if (!n.is_read) { api(`/api/notifications/${n.id}/read`, { method: 'POST' }).then(load).catch(() => {}) }
    setOpen(false)
    const page = { reward: '/rewards', order: '/my-orders' }[n.type]
    if (page) navigate(page)
    else if (n.listing_id) navigate(`/listings/${n.listing_id}`)
  }

  const readAll = async () => { await api('/api/notifications/read-all', { method: 'POST' }).catch(() => {}); load() }

  return (
    <div className="relative" ref={box}>
      <button className="relative p-2 sm:p-2.5 rounded-xl hover:bg-leaf-700" onClick={() => { setOpen((o) => !o); load() }}
        aria-label={t('notif.aria', { n: data.unread })} aria-expanded={open}>
        <span className="text-2xl" aria-hidden="true">🔔</span>
        {data.unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[22px] h-[22px] px-1 rounded-full bg-red-600 text-white text-xs font-bold flex items-center justify-center">
            {data.unread > 99 ? '99+' : data.unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 mt-2 w-[min(22rem,92vw)] bg-white text-soil-900 rounded-2xl shadow-xl border border-soil-100 z-50">
          <div className="flex items-center justify-between px-4 py-3 border-b border-soil-100">
            <span className="font-bold">{t('notif.title')}</span>
            {data.unread > 0 && <button className="text-sm font-semibold text-leaf-700 underline" onClick={readAll}>{t('notif.readAll')}</button>}
          </div>
          <div className="max-h-96 overflow-y-auto">
            {loading ? <div className="p-6 flex justify-center"><Spinner /></div>
              : error ? <p className="p-4 text-red-700">{error.message}</p>
              : !data.items.length ? <p className="p-6 text-center text-soil-600">{t('notif.empty')}</p>
              : data.items.map((n) => (
                <button key={n.id} onClick={() => openItem(n)}
                  className={`w-full text-left px-4 py-3 border-b border-soil-50 hover:bg-leaf-50 ${n.is_read ? '' : 'bg-harvest-400/10'}`}>
                  <p className={`text-sm ${n.is_read ? '' : 'font-semibold'}`}>{!n.is_read && <span className="inline-block w-2 h-2 rounded-full bg-red-600 mr-2 align-middle" />}{n.message}</p>
                  <p className="text-xs text-soil-500 mt-0.5">{dateTime(n.created_at)}</p>
                </button>
              ))}
          </div>
        </div>
      )}
    </div>
  )
}
