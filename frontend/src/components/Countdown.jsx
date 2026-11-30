import { useEffect, useRef } from 'react'
import { useNow } from '../hooks/useData.js'
import { dateTime, remaining } from '../lib/format.js'
import { t } from '../i18n/index.js'

/** "Closes in 2d 5h" + closing date. Calls onExpire once when a running countdown reaches zero. */
export default function Countdown({ closesAt, showDate = true, compact = false, onExpire }) {
  const now = useNow(1000)
  const left = remaining(closesAt, now)
  const wasRunning = useRef(Boolean(left))
  const expireRef = useRef(onExpire)
  expireRef.current = onExpire

  useEffect(() => {
    if (left) { wasRunning.current = true; return }
    if (wasRunning.current) {
      wasRunning.current = false
      // give the server a moment to close it, then let the parent reload
      setTimeout(() => expireRef.current?.(), 1500)
    }
  }, [left])

  const urgent = left && new Date(closesAt).getTime() - now < 3600_000
  return (
    <span className={compact ? '' : 'block'}>
      <span className={`font-semibold ${!left ? 'text-soil-600' : urgent ? 'text-red-700' : 'text-leaf-800'}`}>
        {left ? t('time.closesIn', { left }) : t('time.closed')}
      </span>
      {showDate && <span className="text-sm text-soil-600">{compact ? ' · ' : <br />}{dateTime(closesAt)}</span>}
    </span>
  )
}
