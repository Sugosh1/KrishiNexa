import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { CHAT_UNREAD_POLL_MS } from '../config.js'
import { t } from '../i18n/index.js'
import Icon from './Icon.jsx'

/** Chat icon in the top bar, with the number of unread messages. Opens the Chats page. */
export default function ChatButton() {
  const [unread, setUnread] = useState(0)
  const load = useCallback(() => api('/api/chats/unread').then((d) => setUnread(d.unread)).catch(() => {}), [])
  useEffect(() => {
    load()
    const id = setInterval(load, CHAT_UNREAD_POLL_MS)
    window.addEventListener('kn:chat-read', load)
    return () => { clearInterval(id); window.removeEventListener('kn:chat-read', load) }
  }, [load])
  return (
    <Link to="/chats" className="relative p-2 sm:p-2.5 rounded-xl hover:bg-leaf-700" aria-label={t('chat.aria', { n: unread })}>
      <Icon name="chat" className="w-7 h-7" strokeWidth={2} />
      {unread > 0 && (
        <span className="absolute -top-0.5 -right-0.5 min-w-[22px] h-[22px] px-1 rounded-full bg-red-600 text-white text-xs font-bold flex items-center justify-center">
          {unread > 99 ? '99+' : unread}
        </span>
      )}
    </Link>
  )
}
