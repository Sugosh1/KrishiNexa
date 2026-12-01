import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { t } from '../i18n/index.js'
import { dateTime, kg, perKg, rupees } from '../lib/format.js'
import { Field, Modal, Notice, Spinner, StatusPill } from './ui.jsx'

/**
 * Escrow for one deal: Buyer -> escrow -> farmer. Used on the listing page by both sides.
 * Buyer: Pay now (from wallet), Confirm delivery, Raise a problem. Farmer: sees the status ("Receive shortly")
 * and can answer a problem. The money goes to the farmer when the buyer confirms, or automatically at release_at.
 */
export default function EscrowPanel({ payment: p, listingId, onChanged }) {
  const { user, refreshMe } = useIdentity()
  const [ask, setAsk] = useState(null) // 'pay' | 'confirm' | 'dispute'
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [showLog, setShowLog] = useState(false)
  if (!p) return null
  const isBuyer = p.role === 'buyer'
  const base = `/api/listings/${listingId}/payment`

  const run = async (path, opts) => {
    setBusy(true); setError(null)
    try { const r = await api(path, { method: 'POST', ...opts }); setAsk(null); refreshMe(); onChanged?.(r); return r } catch (e) { setError(e) } finally { setBusy(false) }
  }
  const short = isBuyer && p.can.pay && (user?.wallet ?? 0) < p.amount

  return (
    <div className="card p-5 space-y-4" data-testid="escrow">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h2 className="text-xl font-bold">🔒 {t('escrow.title')}</h2>
        <StatusPill status={p.status} label={t(`escrow.status.${p.status}`)} />
      </div>
      <p className="text-soil-700">{perKg(p.price_per_kg)} × {kg(p.quantity_kg)} = <b>{rupees(p.amount)}</b></p>
      <Steps status={p.status} />

      {/* What this person sees and can do now */}
      {p.status === 'AWAITING_PAYMENT' && (isBuyer ? (
        <div className="space-y-2">
          <p>{t('escrow.payHint')}</p>
          <p className="text-sm">{t('escrow.walletBalance')}: <b>{rupees(user?.wallet ?? 0)}</b></p>
          {short && (
            <Notice kind="warn">
              {t('escrow.notEnough', { need: rupees(p.amount - (user?.wallet ?? 0)) })}{' '}
              <Link to={`/wallet?add=${Math.ceil(p.amount - (user?.wallet ?? 0))}&back=/listings/${listingId}`} className="font-semibold underline">{t('wallet.add')}</Link>
            </Notice>
          )}
          <button className="btn-accent w-full text-lg" disabled={busy || short} onClick={() => setAsk('pay')}>💳 {t('escrow.payNow', { amount: rupees(p.amount) })}</button>
        </div>
      ) : <Notice>⏳ {t('escrow.waitingForBuyer', { name: p.buyer.name })}</Notice>)}

      {p.status === 'PAYMENT_HELD' && (
        <div className="space-y-3">
          <HeldBanner amount={p.amount} />
          {isBuyer ? (
            <>
              <p className="text-soil-700">{t('escrow.buyerHeldHint', { when: dateTime(p.release_at) })}</p>
              <div className="grid sm:grid-cols-2 gap-2">
                <button className="btn-primary" disabled={busy} onClick={() => setAsk('confirm')}>✅ {t('escrow.confirmDelivery')}</button>
                <button className="btn-danger" disabled={busy} onClick={() => setAsk('dispute')}>⚠️ {t('escrow.raiseProblem')}</button>
              </div>
            </>
          ) : (
            <>
              <button type="button" className="btn-outline w-full cursor-default" aria-disabled="true" tabIndex={-1}>⏳ {t('escrow.receiveShortly')}</button>
              <p className="text-soil-700">{t('escrow.farmerHeldHint', { when: dateTime(p.release_at) })}</p>
            </>
          )}
        </div>
      )}

      {p.status === 'DISPUTED' && (
        <div className="space-y-3">
          <Notice kind="warn">⚖️ {isBuyer ? t('escrow.disputedBuyer') : t('escrow.disputedFarmer')}</Notice>
          <DisputeDetails d={p.dispute} />
          {p.can.respond && <FarmerResponse base={base} busy={busy} run={run} />}
        </div>
      )}

      {['COMPLETED', 'PARTIALLY_SETTLED', 'REFUNDED'].includes(p.status) && (
        <div className="space-y-3">
          <Settlement p={p} isBuyer={isBuyer} />
          {p.dispute && <DisputeDetails d={p.dispute} />}
        </div>
      )}

      {error && <Notice kind="error">{error.message}</Notice>}

      <button type="button" className="btn-ghost btn-sm" onClick={() => setShowLog((s) => !s)} aria-expanded={showLog}>
        {showLog ? '▲' : '▼'} {t('escrow.viewTransaction')}
      </button>
      {showLog && (
        <ol className="border-l-4 border-leaf-200 pl-4 space-y-2">
          {p.events.map((e, i) => (
            <li key={i}>
              <p className="text-sm"><StatusPill status={e.status} label={t(`escrow.status.${e.status}`)} /> <span className="text-soil-600">{dateTime(e.at)}</span></p>
              <p className="text-sm text-soil-800">{e.note}</p>
            </li>
          ))}
        </ol>
      )}

      <Modal open={ask === 'pay'} onClose={() => setAsk(null)} title={t('escrow.payNow', { amount: rupees(p.amount) })}>
        <p>{t('escrow.payConfirm', { amount: rupees(p.amount), name: p.farmer.name })}</p>
        <ModalButtons busy={busy} onCancel={() => setAsk(null)} label={t('escrow.payNow', { amount: rupees(p.amount) })}
          confirm="pay into escrow" onConfirm={() => run(`${base}/pay`)} />
      </Modal>
      <Modal open={ask === 'confirm'} onClose={() => setAsk(null)} title={t('escrow.confirmDelivery')}>
        <p>{t('escrow.confirmConfirm', { amount: rupees(p.amount), name: p.farmer.name })}</p>
        <ModalButtons busy={busy} onCancel={() => setAsk(null)} label={t('escrow.confirmDelivery')}
          confirm="confirm delivery and release the money" onConfirm={() => run(`${base}/confirm`)} />
      </Modal>
      <DisputeForm open={ask === 'dispute'} onClose={() => setAsk(null)} busy={busy} error={error}
        onSubmit={(form) => run(`${base}/dispute`, { form })} />
    </div>
  )
}

function Steps({ status }) {
  const order = ['AWAITING_PAYMENT', 'PAYMENT_HELD', 'COMPLETED']
  const at = status === 'DISPUTED' ? 1 : ['PARTIALLY_SETTLED', 'REFUNDED'].includes(status) ? 2 : order.indexOf(status)
  const labels = [t('escrow.step.pay'), t('escrow.step.deliver'), t('escrow.step.release')]
  return (
    <ol className="grid grid-cols-3 gap-1 text-center text-xs font-semibold">
      {labels.map((label, i) => (
        <li key={label} className={`rounded-lg px-1 py-1.5 ${i < at || (i === at && at === 2) ? 'bg-leaf-700 text-white' : i === at ? 'bg-harvest-400 text-soil-900' : 'bg-soil-100 text-soil-600'}`}>
          {i < at || (i === at && at === 2) ? '✓ ' : ''}{label}
        </li>
      ))}
    </ol>
  )
}

function HeldBanner({ amount }) {
  return (
    <div className="rounded-xl border-2 border-leaf-600 bg-leaf-50 p-3 text-center">
      <p className="text-2xl font-extrabold text-leaf-800">{rupees(amount)}</p>
      <p className="text-sm font-bold tracking-wide text-leaf-800 uppercase">{t('escrow.heldInEscrow')}</p>
    </div>
  )
}

function Settlement({ p, isBuyer }) {
  const rows = [[t('escrow.original'), rupees(p.amount)]]
  if (p.refunded) rows.push([t('escrow.refundedToBuyer'), rupees(p.refunded)])
  if (p.released) rows.push([t('escrow.releasedToFarmer'), rupees(p.released)])
  const msg = p.status === 'COMPLETED' ? (isBuyer ? t('escrow.doneBuyer') : t('escrow.doneFarmer', { amount: rupees(p.released) }))
    : p.status === 'REFUNDED' ? t('escrow.refundedMsg') : t('escrow.partialMsg')
  return (
    <div className="space-y-2">
      <Notice kind={p.status === 'REFUNDED' ? 'warn' : 'success'}>{p.status === 'COMPLETED' ? '✅' : '⚖️'} {msg}</Notice>
      <dl className="rounded-xl bg-soil-50 divide-y divide-soil-100">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between px-3 py-2"><dt>{k}</dt><dd className="font-bold">{v}</dd></div>)}
      </dl>
    </div>
  )
}

export function DisputeDetails({ d }) {
  if (!d) return null
  return (
    <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-3 space-y-2 text-sm">
      <p><b>{t('dispute.reasonLabel')}</b> {t(`dispute.reason.${d.reason}`)}</p>
      <p className="whitespace-pre-wrap">{d.description}</p>
      <Photos urls={d.buyer_photos} />
      <div className="border-t border-amber-300 pt-2">
        <p className="font-semibold">{t('dispute.farmerSide')}</p>
        {d.farmer_response ? <p className="whitespace-pre-wrap">{d.farmer_response}</p> : <p className="text-soil-600">{t('dispute.noReplyYet')}</p>}
        <Photos urls={d.farmer_photos} />
      </div>
      {d.status === 'resolved' && (
        <p className="border-t border-amber-300 pt-2"><b>{t('dispute.decision')}:</b> {t(`dispute.outcome.${d.outcome}`)}{d.admin_note ? ` · ${d.admin_note}` : ''}</p>
      )}
    </div>
  )
}

function Photos({ urls }) {
  if (!urls?.length) return null
  return (
    <div className="flex gap-2 flex-wrap">
      {urls.map((u) => <a key={u} href={u} target="_blank" rel="noreferrer"><img src={u} alt={t('dispute.photo')} className="h-20 w-20 object-cover rounded-lg border border-soil-200" /></a>)}
    </div>
  )
}

function ModalButtons({ busy, onCancel, onConfirm, label, confirm }) {
  return (
    <div className="flex gap-3 justify-end mt-5">
      <button className="btn-ghost" onClick={onCancel}>{t('common.cancel')}</button>
      <button className="btn-primary" onClick={onConfirm} disabled={busy} data-confirm={confirm}>
        {busy && <Spinner className="h-5 w-5 text-white" />} {label}
      </button>
    </div>
  )
}

function PhotoPicker({ id, files, setFiles }) {
  const { config } = useIdentity()
  const max = config.dispute_max_photos ?? 3
  return (
    <Field label={t('dispute.photos', { n: max })} htmlFor={id} hint={t('dispute.photosHint')}>
      <input id={id} type="file" accept="image/jpeg,image/png,image/webp" multiple className="input"
        onChange={(e) => setFiles([...e.target.files].slice(0, max))} />
      {files.length > 0 && <p className="text-sm mt-1">{files.map((f) => f.name).join(', ')}</p>}
    </Field>
  )
}

/** Buyer: what went wrong, explain, add photos. The money stays frozen until an admin decides. */
function DisputeForm({ open, onClose, onSubmit, busy, error }) {
  const { config } = useIdentity()
  const [reason, setReason] = useState('')
  const [text, setText] = useState('')
  const [files, setFiles] = useState([])
  const [local, setLocal] = useState({})
  const submit = (e) => {
    e.preventDefault()
    const errs = {}
    if (!reason) errs.reason = t('dispute.chooseReason')
    if (text.trim().length < 10) errs.description = t('dispute.describe')
    setLocal(errs)
    if (Object.keys(errs).length) return
    const form = new FormData()
    form.append('reason', reason)
    form.append('description', text.trim())
    files.forEach((f) => form.append('photos', f))
    onSubmit(form)
  }
  const field = error?.extra?.field
  return (
    <Modal open={open} onClose={onClose} title={t('dispute.title')}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <p className="text-sm text-soil-700">{t('dispute.intro')}</p>
        <Field label={t('dispute.reasonLabel')} htmlFor="dreason" required error={local.reason || (field === 'reason' && error.message)}>
          <select id="dreason" className="input" value={reason} onChange={(e) => setReason(e.target.value)}>
            <option value="">{t('dispute.choose')}</option>
            {(config.dispute_reasons || []).map((r) => <option key={r} value={r}>{t(`dispute.reason.${r}`)}</option>)}
          </select>
        </Field>
        <Field label={t('dispute.explain')} htmlFor="dtext" required error={local.description || (field === 'description' && error.message)}>
          <textarea id="dtext" rows={4} className="input" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder={t('dispute.explainPlaceholder')} />
        </Field>
        <PhotoPicker id="dphotos" files={files} setFiles={setFiles} />
        {error && !field && <Notice kind="error">{error.message}</Notice>}
        <div className="flex gap-3 justify-end">
          <button type="button" className="btn-ghost" onClick={onClose}>{t('common.cancel')}</button>
          <button className="btn-danger" disabled={busy} data-confirm="submit the complaint">{busy && <Spinner className="h-5 w-5" />} {t('dispute.submit')}</button>
        </div>
      </form>
    </Modal>
  )
}

/** Farmer: send your side once (text + photos) for the admin to read. */
function FarmerResponse({ base, busy, run }) {
  const [text, setText] = useState('')
  const [files, setFiles] = useState([])
  const [err, setErr] = useState(null)
  const send = (e) => {
    e.preventDefault()
    if (text.trim().length < 10) { setErr(t('dispute.describeSide')); return }
    setErr(null)
    const form = new FormData()
    form.append('response', text.trim())
    files.forEach((f) => form.append('photos', f))
    run(`${base}/dispute/response`, { form })
  }
  return (
    <form onSubmit={send} className="space-y-3 rounded-xl bg-soil-50 p-3" noValidate>
      <Field label={t('dispute.yourSide')} htmlFor="fresp" error={err}>
        <textarea id="fresp" rows={3} className="input" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
      </Field>
      <PhotoPicker id="fphotos" files={files} setFiles={setFiles} />
      <button className="btn-primary w-full" disabled={busy} data-confirm="send my side to the admin">{busy && <Spinner className="h-5 w-5 text-white" />} {t('dispute.sendSide')}</button>
    </form>
  )
}
