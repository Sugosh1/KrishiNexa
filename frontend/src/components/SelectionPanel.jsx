import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { t } from '../i18n/index.js'
import { kg, perKg, rupees } from '../lib/format.js'
import { SpamChip } from './BidGraph.jsx'
import Icon from './Icon.jsx'
import { ErrorState, Loading, Modal, Notice, Spinner, StatusPill } from './ui.jsx'

/** Seller-only panel after bidding closes: choose primary + up to 2 backups, decline, complete. */
export default function SelectionPanel({ listingId, status, onChanged }) {
  const navigate = useNavigate()
  const { config } = useIdentity()
  const [view, setView] = useState(null)
  const [error, setError] = useState(null)
  const [primary, setPrimary] = useState(null)
  const [backups, setBackups] = useState([])
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)
  const [confirm, setConfirm] = useState(null) // 'decline' | 'complete' | 'cancel'

  const load = async () => {
    try {
      const v = await api(`/api/listings/${listingId}/selection`)
      setView(v)
      setError(null)
      const first = v.candidates.find((c) => !c.declined)
      setPrimary((p) => p ?? first?.bidder_id ?? null)
    } catch (e) { setError(e) }
  }
  useEffect(() => { load() }, [listingId, status]) // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (fn) => {
    setBusy(true); setActionError(null)
    try { const v = await fn(); if (v?.candidates) setView(v); setBackups([]); setPrimary(null); onChanged?.(); await load() } catch (e) { setActionError(e.message) } finally { setBusy(false); setConfirm(null) }
  }

  if (error) return <ErrorState error={error} onRetry={load} />
  if (!view) return <Loading />

  const maxBackups = view.max_backups ?? 2
  const toggleBackup = (id) => setBackups((b) => (b.includes(id) ? b.filter((x) => x !== id) : b.length < maxBackups ? [...b, id] : b))
  const choosePrimary = (id) => { setPrimary(id); setBackups((b) => b.filter((x) => x !== id)) }

  if (view.status === 'cancelled') return <Notice>{t('select.cancelled')}</Notice>
  const offer = (c) => `${perKg(c.amount)} × ${kg(c.quantity_kg)} = ${rupees(c.total)}`

  // ---- No bids ----
  if (view.no_bids) {
    return (
      <div className="card p-5 space-y-3">
        <h2 className="text-xl font-bold">{t('select.noBids')}</h2>
        <p className="text-soil-700">{t('select.noBidsHint')}</p>
        <div className="flex flex-wrap gap-3">
          <button className="btn-primary" onClick={() => navigate(`/sell?relist=${listingId}`)}>{t('select.relist')}</button>
          <button className="btn-outline" onClick={() => setConfirm('cancel')}>{t('select.close')}</button>
        </div>
        {actionError && <Notice kind="error">{actionError}</Notice>}
        <ConfirmModal open={confirm === 'cancel'} title={t('select.close')} body={t('select.closeConfirm')} busy={busy}
          onCancel={() => setConfirm(null)} onConfirm={() => run(() => api(`/api/listings/${listingId}/cancel`, { method: 'POST' }))} />
      </div>
    )
  }

  const sel = view.selection
  const primarySel = sel.primary

  // ---- Deal pending or sold: show the chosen buyer's contact ----
  if (primarySel) {
    const c = primarySel.contact
    const sold = view.status === 'sold'
    return (
      <div className="card p-5 space-y-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h2 className="text-xl font-bold">{sold ? t('select.soldTitle') : t('select.dealTitle')}</h2>
          <StatusPill status={view.status} />
        </div>
        <div className="rounded-xl bg-leaf-50 border-2 border-leaf-200 p-4">
          <p className="text-sm font-semibold text-leaf-800 uppercase tracking-wide">{t('select.primary')}</p>
          <p className="font-semibold text-leaf-900">{offer(primarySel)}</p>
          <p className="text-lg font-bold mt-1">{c.name}</p>
          <dl className="mt-2 grid sm:grid-cols-2 gap-x-4 gap-y-1 text-soil-800">
            <div>📞 <a className="font-semibold underline text-leaf-800" href={`tel:${c.phone}`}>{c.phone}</a></div>
            <div>✉️ {c.email || t('select.noEmail')}</div>
            <div className="sm:col-span-2">📍 {c.location}</div>
          </dl>
          <Link to={`/chats?listing=${listingId}&buyer=${primarySel.bidder_id}`} className="btn-outline btn-sm mt-3">
            <Icon name="chat" /> {t('chat.withBuyer', { name: c.name })}
          </Link>
        </div>
        {sold && (
          <Notice kind="success">
            🎁 {t('select.rewardEarned', { p: config.reward_percent })} <Link to="/rewards" className="font-semibold underline">{t('select.seeRewards')}</Link>
          </Notice>
        )}
        {['backup1', 'backup2'].filter((r) => sel[r]).length > 0 && (
          <div>
            <p className="font-semibold mb-1">{t('select.backups')}</p>
            <ul className="space-y-1">
              {['backup1', 'backup2'].filter((r) => sel[r]).map((r) => (
                <li key={r} className="flex justify-between rounded-lg bg-soil-50 px-3 py-2">
                  <span><b>{t(`select.${r}`)}</b> · {sel[r].label}</span><span className="font-semibold text-right">{offer(sel[r])}</span>
                </li>
              ))}
            </ul>
            <p className="text-sm text-soil-600 mt-1">{t('select.backupPrivacy')}</p>
          </div>
        )}
        {!sold && (
          <div className="flex flex-wrap gap-3">
            <button className="btn-primary" disabled={busy} onClick={() => setConfirm('complete')}>✅ {t('select.complete')}</button>
            <button className="btn-danger" disabled={busy} onClick={() => setConfirm('decline')}>{t('select.decline')}</button>
          </div>
        )}
        {actionError && <Notice kind="error">{actionError}</Notice>}
        <ConfirmModal open={confirm === 'complete'} title={t('select.complete')} busy={busy}
          body={<>{t('select.completeConfirm', { name: c.name })} {primarySel.quantity_kg < view.listing.quantity_kg && <b>{t('select.restRelisted', { qty: kg(view.listing.quantity_kg - primarySel.quantity_kg) })}</b>}</>}
          onCancel={() => setConfirm(null)} onConfirm={() => run(() => api(`/api/listings/${listingId}/selection/complete`, { method: 'POST' }))} />
        <ConfirmModal open={confirm === 'decline'} title={t('select.decline')} busy={busy}
          body={sel.backup1 ? t('select.declineConfirm', { next: sel.backup1.label }) : t('select.declineNoBackup')}
          onCancel={() => setConfirm(null)} onConfirm={() => run(() => api(`/api/listings/${listingId}/selection/decline`, { method: 'POST' }))} />
      </div>
    )
  }

  // ---- Closed with bids: choose ----
  const available = view.candidates.filter((c) => !c.declined)
  return (
    <div className="card p-5 space-y-4">
      {view.needs_reminder && <Notice kind="warn">⏰ {t('select.reminder')}</Notice>}
      <div>
        <h2 className="text-xl font-bold">{t('select.title')}</h2>
        <p className="text-soil-700">{t('select.hint', { n: maxBackups })}</p>
        <p className="text-sm text-soil-600">{t('select.rankedByTotal')}</p>
      </div>
      {!available.length ? <Notice>{t('select.allDeclined')}</Notice> : (
        <ul className="space-y-2">
          {view.candidates.map((c, i) => {
            const isPrimary = primary === c.bidder_id
            const bIdx = backups.indexOf(c.bidder_id)
            return (
              <li key={c.bidder_id} className={`rounded-xl border-2 p-3 flex flex-wrap items-center gap-3 ${c.declined ? 'opacity-50 border-soil-100' : isPrimary ? 'border-leaf-600 bg-leaf-50' : bIdx >= 0 ? 'border-harvest-500 bg-harvest-400/10' : 'border-soil-100'}`}>
                <div className="flex-1 min-w-[10rem]">
                  <p className="font-bold">{c.label} {i === 0 && <span className="chip bg-harvest-400 text-soil-900 ml-1">👑 {t('graph.topBid')}</span>}</p>
                  <p className="text-leaf-800 font-semibold">{offer(c)}</p>
                  <p className="text-sm">{t('spam.label')}: <SpamChip spam={c.spam} /></p>
                  {c.declined && <p className="text-sm text-red-700">{t('select.declinedBefore')}</p>}
                </div>
                {!c.declined && (
                  <div className="flex gap-2">
                    <button type="button" className={isPrimary ? 'btn-primary btn-sm' : 'btn-outline btn-sm'} onClick={() => choosePrimary(c.bidder_id)} aria-pressed={isPrimary}>
                      {isPrimary ? `✓ ${t('select.primary')}` : t('select.makePrimary')}
                    </button>
                    <button type="button" disabled={isPrimary || (bIdx < 0 && backups.length >= maxBackups)}
                      className={bIdx >= 0 ? 'btn-accent btn-sm' : 'btn-ghost btn-sm border border-soil-200'} onClick={() => toggleBackup(c.bidder_id)} aria-pressed={bIdx >= 0}>
                      {bIdx >= 0 ? `✓ ${t('select.backupN', { n: bIdx + 1 })}` : t('select.makeBackup')}
                    </button>
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      )}
      {actionError && <Notice kind="error">{actionError}</Notice>}
      {available.length > 0 && (
        <button className="btn-primary w-full" disabled={!primary || busy} data-confirm="choose this buyer and backups"
          onClick={() => run(() => api(`/api/listings/${listingId}/selection`, { method: 'POST', body: { primary_bidder_id: primary, backup_bidder_ids: backups } }))}>
          {busy && <Spinner className="h-5 w-5 text-white" />} {t('select.confirm')}
        </button>
      )}
      <p className="text-sm text-soil-600">{t('select.privacy')}</p>
    </div>
  )
}

function ConfirmModal({ open, title, body, onConfirm, onCancel, busy }) {
  return (
    <Modal open={open} onClose={onCancel} title={title}>
      <p className="text-soil-800">{body}</p>
      <div className="flex gap-3 justify-end mt-5">
        <button className="btn-ghost" onClick={onCancel}>{t('common.cancel')}</button>
        <button className="btn-primary" onClick={onConfirm} disabled={busy} data-confirm={title}>{busy && <Spinner className="h-5 w-5 text-white" />} {t('common.confirm')}</button>
      </div>
    </Modal>
  )
}
