import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { t } from '../i18n/index.js'
import { kg, perKg, rupees, total } from '../lib/format.js'
import { SpamChip } from './BidGraph.jsx'
import { Field, Notice, Spinner } from './ui.jsx'

/**
 * Bid form for buyers: price per kg and how many kg you want (up to the farmer's full quantity).
 * Offers are ranked by total = price × kg. The server re-checks every rule; the client checks only to give
 * quick feedback.
 */
export default function BidPanel({ listing, live, onPlaced, onWithdrawn }) {
  const { user, requireIdentity, refreshMe, config } = useIdentity()
  const myBar = user && live.bars.find((b) => b.bidder_id === user.id)
  const withdrawn = Boolean(listing.my_offer?.withdrawn)
  const [amount, setAmount] = useState('')
  const [qty, setQty] = useState(String(myBar?.quantity_kg ?? listing.quantity_kg))
  const [errors, setErrors] = useState({})
  const [success, setSuccess] = useState(null)
  const [busy, setBusy] = useState(false)
  const [askWithdraw, setAskWithdraw] = useState(false)

  const top = live.top_offer
  const minQty = config.min_bid_quantity_kg ?? 1
  const newTotal = Number(amount) > 0 && Number(qty) > 0 ? total(amount, qty) : null

  // Someone outbid you: the old "bid placed" message no longer applies.
  useEffect(() => { if (myBar && !myBar.is_top) setSuccess(null) }, [myBar?.is_top]) // eslint-disable-line react-hooks/exhaustive-deps

  /** Quick checks before anything else, so a mistake is reported before asking to sign in. */
  const check = () => {
    const errs = {}
    const v = Number(amount)
    const q = Number(qty)
    if (!amount || !Number.isFinite(v) || v <= 0) errs.amount = t('bid.enterAmount')
    else if (v < live.base_price) errs.amount = t('bid.tooLowBase', { min: perKg(live.base_price) })
    if (!qty || !Number.isFinite(q) || q < minQty || q > listing.quantity_kg) errs.qty = t('bid.qtyRange', { min: kg(minQty), max: kg(listing.quantity_kg) })
    if (!errs.amount && !errs.qty && myBar && total(v, q) <= myBar.total) errs.amount = t('bid.mustGrow', { total: rupees(myBar.total) })
    return errs
  }

  const submit = async () => {
    setBusy(true)
    try {
      const res = await api(`/api/listings/${listing.id}/bids`, { method: 'POST', body: { amount: Number(amount), quantity_kg: Number(qty) } })
      onPlaced?.(res)
      if (!myBar) refreshMe() // first bid here: the spam rate now counts this auction
      setSuccess(t('bid.placed', { amount: perKg(Number(amount)), qty: kg(Number(qty)), total: rupees(total(amount, qty)) }))
      setAmount('')
    } catch (e) {
      setErrors(e.extra?.field === 'quantity_kg' ? { qty: e.message } : { amount: e.message })
    } finally { setBusy(false) }
  }

  const onSubmit = (e) => {
    e.preventDefault()
    setSuccess(null)
    const errs = check()
    setErrors(errs)
    if (Object.keys(errs).length) return
    requireIdentity(() => submit())
  }

  const withdraw = async () => {
    setBusy(true)
    try {
      const res = await api(`/api/listings/${listing.id}/bids/withdraw`, { method: 'POST' })
      setAskWithdraw(false)
      onPlaced?.(res)
      onWithdrawn?.()
      refreshMe()
    } catch (e) {
      setErrors({ amount: e.message })
    } finally { setBusy(false) }
  }

  if (withdrawn) {
    return (
      <div className="card p-5 space-y-3">
        <h2 className="text-xl font-bold">{t('bid.title')}</h2>
        <Notice kind="warn">↩️ {t('bid.withdrawnNotice')}</Notice>
        {user?.spam && <p className="text-sm">{t('spam.yours')} <SpamChip spam={user.spam.as_bidder} /></p>}
      </div>
    )
  }

  const setField = (setter, key) => (e) => { setter(e.target.value); setErrors((x) => ({ ...x, [key]: undefined })) }
  return (
    <div className="card p-5 space-y-4">
      <h2 className="text-xl font-bold">{t('bid.title')}</h2>

      {myBar && (
        myBar.is_top
          ? <Notice kind="success">🏆 <b>{t('bid.youLead')}</b> · {perKg(myBar.amount)} × {kg(myBar.quantity_kg)} = {rupees(myBar.total)}</Notice>
          : <Notice kind="error">⚠️ <b>{t('bid.outbid')}</b> {t('bid.yourOffer', { amount: perKg(myBar.amount), qty: kg(myBar.quantity_kg), total: rupees(myBar.total) })}</Notice>
      )}

      <div className="rounded-xl bg-soil-50 p-3">
        <p className="text-sm text-soil-600">{t('bid.topOffer')}</p>
        {top
          ? <p className="font-extrabold text-leaf-800 text-lg">{perKg(top.amount)} × {kg(top.quantity_kg)} = {rupees(top.total)}</p>
          : <p className="font-bold">{t('card.noBids')}</p>}
        <p className="text-sm text-soil-600 mt-1">{t('bid.available', { qty: kg(listing.quantity_kg), base: perKg(live.base_price) })}</p>
      </div>

      <form onSubmit={onSubmit} noValidate className="space-y-3">
        <Field label={t('bid.amount')} htmlFor="bid" error={errors.amount} hint={t('bid.hintPrice')}>
          <div className="relative">
            <span className="absolute left-4 top-1/2 -translate-y-1/2 font-bold text-soil-600">₹</span>
            <input id="bid" type="number" inputMode="decimal" step="0.5" min={live.base_price} className={`input pl-8 pr-20 text-xl font-bold ${errors.amount ? 'input-error' : ''}`}
              value={amount} onChange={setField(setAmount, 'amount')} placeholder={String(myBar?.amount ?? live.base_price)} aria-invalid={Boolean(errors.amount)} />
            <span className="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-soil-600">{t('common.perKg')}</span>
          </div>
        </Field>
        <Field label={t('bid.quantity')} htmlFor="bidqty" error={errors.qty} hint={t('bid.hintQty', { max: kg(listing.quantity_kg) })}>
          <div className="relative">
            <input id="bidqty" type="number" inputMode="decimal" step="1" min={minQty} max={listing.quantity_kg} className={`input pr-14 text-xl font-bold ${errors.qty ? 'input-error' : ''}`}
              value={qty} onChange={setField(setQty, 'qty')} aria-invalid={Boolean(errors.qty)} />
            <span className="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-soil-600">{t('common.kg')}</span>
          </div>
        </Field>
        <div className="flex gap-2 flex-wrap">
          <button type="button" className="btn-outline btn-sm" onClick={() => { setQty(String(listing.quantity_kg)); setErrors((x) => ({ ...x, qty: undefined })) }}>{t('bid.allQty', { qty: kg(listing.quantity_kg) })}</button>
          {[0, 1, 2].map((extra) => {
            const v = +((myBar?.amount ?? live.base_price) + extra).toFixed(2)
            return <button key={extra} type="button" className="btn-outline btn-sm" onClick={() => { setAmount(String(v)); setErrors((x) => ({ ...x, amount: undefined })) }}>₹{v}</button>
          })}
        </div>
        <div className="rounded-xl bg-leaf-50 p-3 flex justify-between items-center" aria-live="polite">
          <span className="font-semibold">{t('bid.yourTotal')}</span>
          <span className="text-xl font-extrabold text-leaf-800">{newTotal != null ? rupees(newTotal) : '—'}</span>
        </div>
        <button className="btn-accent w-full text-lg" disabled={busy} data-confirm="place a bid">{busy && <Spinner className="h-5 w-5" />} {myBar ? t('bid.raise') : t('bid.place')}</button>
        {success && <Notice kind="success">✅ {success}</Notice>}
      </form>

      {myBar && (
        askWithdraw ? (
          <div className="rounded-xl border-2 border-red-200 bg-red-50 p-3 space-y-2">
            <p className="font-semibold text-red-800">{t('bid.withdrawAsk')}</p>
            <p className="text-sm text-red-800">{t('bid.withdrawWarn')}</p>
            <div className="flex gap-2">
              <button className="btn-sm rounded-xl px-3 py-2 font-semibold bg-red-700 text-white hover:bg-red-800" onClick={withdraw} disabled={busy} data-confirm="withdraw my bid">{t('bid.withdrawYes')}</button>
              <button className="btn-outline btn-sm" onClick={() => setAskWithdraw(false)}>{t('common.cancel')}</button>
            </div>
          </div>
        ) : (
          <button className="btn-ghost btn-sm text-red-700 w-full" onClick={() => setAskWithdraw(true)}>↩️ {t('bid.withdraw')}</button>
        )
      )}

      {user && (
        <p className="text-sm text-soil-600">
          {t('bid.biddingAs', { name: user.name })} {user.spam && <>· {t('spam.yours')} <SpamChip spam={user.spam.as_bidder} /></>}
          <br />{t('bid.privacy')}
        </p>
      )}
    </div>
  )
}
