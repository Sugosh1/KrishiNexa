import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { t } from '../i18n/index.js'
import { perKg } from '../lib/format.js'
import { Field, Notice, Spinner } from './ui.jsx'

/** Bid form for buyers. The server re-checks every rule; the client checks only to give quick feedback. */
export default function BidPanel({ listing, live, onPlaced }) {
  const { user, requireIdentity } = useIdentity()
  const [amount, setAmount] = useState('')
  const [error, setError] = useState(null)
  const [success, setSuccess] = useState(null)
  const [busy, setBusy] = useState(false)

  const inc = live.min_increment ?? 1
  const top = live.top_bid
  const minBid = top != null ? +(top + inc).toFixed(2) : live.base_price
  const myBar = user && live.bars.find((b) => b.bidder_id === user.id)

  // Someone outbid you: the old "bid placed" message no longer applies.
  useEffect(() => { if (myBar && !myBar.is_top) setSuccess(null) }, [myBar?.is_top]) // eslint-disable-line react-hooks/exhaustive-deps

  /** Quick check before anything else, so a too-low amount is reported before asking for details. */
  const check = (value) => {
    const v = Number(value)
    if (!value || !Number.isFinite(v) || v <= 0) return t('bid.enterAmount')
    if (v < minBid) return top != null ? t('bid.tooLowTop', { min: perKg(minBid), top: perKg(top) }) : t('bid.tooLowBase', { min: perKg(minBid) })
    return null
  }

  const submit = async (value) => {
    const v = Number(value)
    setBusy(true)
    try {
      const res = await api(`/api/listings/${listing.id}/bids`, { method: 'POST', body: { amount: v, seen_top: top } })
      onPlaced?.(res)
      setSuccess(t('bid.placed', { amount: perKg(v) }))
      setAmount('')
    } catch (e) {
      setError(e.message)
    } finally { setBusy(false) }
  }

  const onSubmit = (e) => {
    e.preventDefault()
    setError(null); setSuccess(null)
    const problem = check(amount)
    if (problem) { setError(problem); return }
    // First bid from this browser? Ask for name, phone and location, then place the bid.
    requireIdentity(() => submit(amount))
  }

  return (
    <div className="card p-5 space-y-4">
      <h2 className="text-xl font-bold">{t('bid.title')}</h2>

      {myBar && (
        myBar.is_top
          ? <Notice kind="success">🏆 <b>{t('bid.youLead')}</b> · {perKg(myBar.amount)}</Notice>
          : <Notice kind="error">⚠️ <b>{t('bid.outbid')}</b> {t('bid.yourBid', { amount: perKg(myBar.amount) })}</Notice>
      )}

      <div className="grid grid-cols-2 gap-3 text-center">
        <div className="rounded-xl bg-soil-50 p-3"><p className="text-sm text-soil-600">{t('card.top')}</p><p className="text-xl font-extrabold text-leaf-800">{top != null ? perKg(top) : t('card.noBids')}</p></div>
        <div className="rounded-xl bg-soil-50 p-3"><p className="text-sm text-soil-600">{t('bid.minNext')}</p><p className="text-xl font-extrabold">{perKg(minBid)}</p></div>
      </div>

      <form onSubmit={onSubmit} noValidate className="space-y-3">
        <Field label={t('bid.amount')} htmlFor="bid" error={error} hint={t('bid.hint', { inc: perKg(inc) })}>
          <div className="relative">
            <span className="absolute left-4 top-1/2 -translate-y-1/2 font-bold text-soil-600">₹</span>
            <input id="bid" type="number" inputMode="decimal" step="0.5" min={minBid} className={`input pl-8 pr-20 text-xl font-bold ${error ? 'input-error' : ''}`}
              value={amount} onChange={(e) => { setAmount(e.target.value); setError(null) }} placeholder={String(minBid)} aria-invalid={Boolean(error)} />
            <span className="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-soil-600">{t('common.perKg')}</span>
          </div>
        </Field>
        <div className="flex gap-2 flex-wrap">
          {[0, 1, 4].map((extra) => {
            const v = +(minBid + extra).toFixed(2)
            return <button key={extra} type="button" className="btn-outline btn-sm" onClick={() => { setAmount(String(v)); setError(null) }}>₹{v}</button>
          })}
        </div>
        <button className="btn-accent w-full text-lg" disabled={busy} data-confirm="place a bid">{busy && <Spinner className="h-5 w-5" />} {t('bid.place')}</button>
        {success && <Notice kind="success">✅ {success}</Notice>}
      </form>

      {user && (
        <p className="text-sm text-soil-600">
          {t('bid.biddingAs', { name: user.name })}
          <br />{t('bid.privacy')}
        </p>
      )}
    </div>
  )
}
