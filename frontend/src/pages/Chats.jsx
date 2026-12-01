import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import Icon from '../components/Icon.jsx'
import { EmptyState, ErrorState, Loading, Notice, PageHeader, Spinner } from '../components/ui.jsx'
import { CHAT_POLL_MS } from '../config.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import { dateTime, kg } from '../lib/format.js'

/** Deal chats: farmer <-> the buyer they chose. List on the left, conversation on the right (one at a time on phones). */
export default function Chats() {
  const [params, setParams] = useSearchParams()
  const listing = Number(params.get('listing')) || null
  const buyer = Number(params.get('buyer')) || null
  const list = useFetch('/api/chats')
  const open = (c) => setParams({ listing: c.listing_id, buyer: c.buyer_id })
  const active = listing && buyer ? `${listing}-${buyer}` : null

  return (
    <div>
      <PageHeader title={t('chat.title')} />
      <p className="-mt-3 mb-4 text-soil-700">{t('chat.intro')}</p>
      {list.loading && !list.data ? <Loading /> : list.error ? <ErrorState error={list.error} onRetry={list.reload} /> : !list.data.chats.length ? (
        <EmptyState icon="💬" title={t('chat.empty')}>{t('chat.emptyHint')}</EmptyState>
      ) : (
        <div className="card overflow-hidden grid md:grid-cols-[20rem_1fr] md:h-[70vh] md:min-h-[28rem]">
          <ul className={`md:border-r border-soil-100 overflow-y-auto ${active ? 'hidden md:block' : ''}`} aria-label={t('chat.title')}>
            {list.data.chats.map((c) => {
              const key = `${c.listing_id}-${c.buyer_id}`
              return (
                <li key={key}>
                  <button onClick={() => open(c)} aria-current={key === active}
                    className={`w-full text-left flex gap-3 px-3 py-3 border-b border-soil-50 hover:bg-leaf-50 ${key === active ? 'bg-leaf-50' : ''}`}>
                    <img src={c.photo_url} alt="" className="w-12 h-12 rounded-xl object-cover bg-soil-100 shrink-0" />
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center justify-between gap-2">
                        <span className="font-bold truncate">{c.other.name}</span>
                        {c.unread > 0 && <span className="min-w-[22px] h-[22px] px-1 rounded-full bg-red-600 text-white text-xs font-bold flex items-center justify-center">{c.unread}</span>}
                      </span>
                      <span className="block text-xs text-soil-600 truncate">{t(c.other.role === 'farmer' ? 'chat.roleFarmer' : 'chat.roleBuyer')} · {t('chat.about', { crop: tName('crop', c.crop_name), qty: kg(c.quantity_kg) })}</span>
                      <span className={`block text-sm truncate ${c.unread ? 'font-semibold text-soil-900' : 'text-soil-600'}`}>
                        {c.last ? `${c.last.mine ? `${t('chat.you')}: ` : ''}${c.last.body}` : t('chat.noMessages')}
                      </span>
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
          <div className={`${active ? '' : 'hidden md:flex'} flex flex-col min-h-[60vh] md:min-h-0`}>
            {active ? (
              <Conversation key={active} listingId={listing} buyerId={buyer} onBack={() => setParams({})} onActivity={list.reload} />
            ) : (
              <div className="flex-1 flex items-center justify-center text-soil-500 p-6">{t('chat.pick')}</div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

function Conversation({ listingId, buyerId, onBack, onActivity }) {
  const { config } = useIdentity()
  const [meta, setMeta] = useState(null)
  const [messages, setMessages] = useState([])
  const [error, setError] = useState(null)
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState(null)
  const lastId = useRef(0)
  const scroller = useRef(null)
  const base = `/api/chats/${listingId}/${buyerId}`

  const load = useCallback(async () => {
    try {
      const d = await api(`${base}?after=${lastId.current}`)
      setMeta(d)
      setError(null)
      if (d.messages.length) {
        lastId.current = d.messages[d.messages.length - 1].id
        setMessages((m) => [...m, ...d.messages.filter((x) => !m.some((y) => y.id === x.id))])
        if (d.messages.some((x) => !x.mine)) { window.dispatchEvent(new Event('kn:chat-read')); onActivity?.() }
      }
    } catch (e) { setError(e) }
  }, [base, onActivity])

  useEffect(() => {
    load()
    const id = setInterval(load, CHAT_POLL_MS)
    return () => clearInterval(id)
  }, [load])

  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight }) }, [messages.length])

  const send = async (e) => {
    e.preventDefault()
    const body = text.trim()
    if (!body || sending) return
    setSending(true); setSendError(null)
    try {
      const m = await api(base, { method: 'POST', body: { body } })
      setText('')
      lastId.current = Math.max(lastId.current, m.id)
      setMessages((list) => (list.some((x) => x.id === m.id) ? list : [...list, m]))
      onActivity?.()
    } catch (err) { setSendError(err.message) } finally { setSending(false) }
  }

  if (error && !meta) return <div className="p-4"><ErrorState error={error} onRetry={load} /></div>
  if (!meta) return <Loading />

  return (
    <>
      <div className="flex items-center gap-3 px-3 sm:px-4 py-3 border-b border-soil-100 bg-leaf-50/60">
        <button className="md:hidden btn-ghost btn-sm -ml-1" onClick={onBack}>← {t('chat.back')}</button>
        <div className="min-w-0 flex-1">
          <p className="font-bold truncate">{meta.other.name} <span className="font-normal text-sm text-soil-600">· {t(meta.other.role === 'farmer' ? 'chat.roleFarmer' : 'chat.roleBuyer')}</span></p>
          <p className="text-sm text-soil-600 truncate">{t('chat.about', { crop: tName('crop', meta.crop_name), qty: kg(meta.quantity_kg) })}</p>
        </div>
        <Link to={`/listings/${meta.listing_id}`} className="btn-ghost btn-sm whitespace-nowrap">{t('chat.openListing')}</Link>
      </div>

      <div ref={scroller} className="flex-1 overflow-y-auto px-3 sm:px-4 py-4 space-y-2 bg-soil-50/50 min-h-[16rem]" aria-live="polite">
        {!messages.length ? <p className="text-center text-soil-500 py-8">{t('chat.noMessages')}</p> : messages.map((m) => (
          <div key={m.id} className={`flex ${m.mine ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[80%] rounded-2xl px-3.5 py-2 shadow-sm ${m.mine ? 'bg-leaf-700 text-white rounded-br-md' : 'bg-white text-soil-900 rounded-bl-md border border-soil-100'}`}>
              <p className="whitespace-pre-wrap break-words">{m.body}</p>
              <p className={`text-[11px] mt-0.5 ${m.mine ? 'text-leaf-100' : 'text-soil-500'}`}>{m.mine ? t('chat.you') : m.sender} · {dateTime(m.created_at)}</p>
            </div>
          </div>
        ))}
      </div>

      {meta.can_send ? (
        <form onSubmit={send} className="border-t border-soil-100 p-2 sm:p-3 flex gap-2 items-end">
          <label className="flex-1">
            <span className="sr-only">{t('chat.placeholder')}</span>
            <textarea rows={1} maxLength={config.chat_message_max} value={text} onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) send(e) }}
              placeholder={t('chat.placeholder')} className="input resize-none py-2.5" />
          </label>
          <button className="btn-primary px-4" disabled={sending || !text.trim()} aria-label={t('chat.send')}>
            {sending ? <Spinner className="h-5 w-5 text-white" /> : <Icon name="send" />} <span className="hidden sm:inline">{t('chat.send')}</span>
          </button>
        </form>
      ) : (
        <div className="border-t border-soil-100 p-3"><Notice>{t('chat.closed')}</Notice></div>
      )}
      {sendError && <div className="px-3 pb-3"><Notice kind="error">{sendError}</Notice></div>}
    </>
  )
}
