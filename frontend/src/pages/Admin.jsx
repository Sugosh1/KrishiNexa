import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { EmptyState, ErrorState, Field, Loading, Modal, Notice, PageHeader, Spinner, StatusPill } from '../components/ui.jsx'
import { ALLOWED_IMAGE_TYPES } from '../config.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t, tName } from '../i18n/index.js'
import { dateOnly, dateTime, kg, perKg, rupees } from '../lib/format.js'
import { orderStatus } from './MyOrders.jsx'
import { DisputeDetails } from '../components/EscrowPanel.jsx'

const LABELS = ['Farmer', 'Bidder', 'Both', 'Registered only']
const TABS = ['users', 'disputes', 'overview', 'listings', 'products', 'orders']

/** Admin page (admin accounts only): users and bans, escrow disputes, listings, stats and AgriMart. */
export default function Admin() {
  const stats = useFetch('/api/admin/stats')
  const [params, setParams] = useSearchParams()
  const tab = TABS.includes(params.get('tab')) ? params.get('tab') : 'users'
  const setTab = (k) => setParams({ tab: k }, { replace: true })

  if (stats.loading && !stats.data) return <Loading />
  if (stats.error && !stats.data) return <ErrorState error={stats.error} onRetry={stats.reload} />

  return (
    <div>
      <PageHeader title={t('admin.title')} />
      <div className="mb-4"><Notice kind="warn">🔐 {t('admin.privacy')}</Notice></div>
      <div className="flex gap-2 overflow-x-auto pb-2 mb-4" role="tablist">
        {TABS.map((k) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={`btn-sm rounded-full px-4 font-semibold whitespace-nowrap ${tab === k ? 'bg-leaf-700 text-white' : 'bg-white border border-soil-200'}`}>
            {t(`admin.tab.${k}`)}{k === 'disputes' && stats.data.open_disputes > 0 && <span className="ml-1 chip bg-red-600 text-white">{stats.data.open_disputes}</span>}
          </button>
        ))}
      </div>
      {tab === 'users' && <UsersTable onChange={stats.reload} />}
      {tab === 'disputes' && <DisputesAdmin onChange={stats.reload} />}
      {tab === 'overview' && <Overview s={stats.data} />}
      {tab === 'listings' && <ListingsTable />}
      {tab === 'products' && <ProductsAdmin onChange={stats.reload} />}
      {tab === 'orders' && <OrdersAdmin />}
    </div>
  )
}

function StatCard({ label, value, tone = 'leaf' }) {
  const tones = { leaf: 'border-leaf-200', harvest: 'border-harvest-500', soil: 'border-soil-200' }
  return (
    <div className={`card p-4 border-l-4 ${tones[tone]}`}>
      <p className="text-sm text-soil-600">{label}</p>
      <p className="text-3xl font-extrabold text-soil-900">{value}</p>
    </div>
  )
}

function Overview({ s }) {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label={t('admin.totalUsers')} value={s.total_users} />
        {LABELS.map((l) => <StatCard key={l} label={t(`label.${l}`)} value={s.labels[l]} tone="soil" />)}
        <StatCard label={t('admin.totalListings')} value={s.total_listings} />
        <StatCard label={t('admin.totalBids')} value={s.total_bids} tone="harvest" />
        <StatCard label={t('admin.activeAuctions')} value={s.active_auctions} tone="harvest" />
        <StatCard label={t('admin.products')} value={s.products} />
        <StatCard label={t('admin.orders')} value={s.orders} tone="harvest" />
        <StatCard label={t('admin.coupons')} value={`${s.coupons_issued} / ${s.coupons_used}`} tone="soil" />
        <StatCard label={t('admin.openDisputes')} value={s.open_disputes} tone="harvest" />
        <StatCard label={t('admin.heldInEscrow')} value={rupees(s.held_in_escrow)} />
        <StatCard label={t('admin.bannedUsers')} value={s.banned_users} tone="soil" />
      </div>
      <div className="grid md:grid-cols-3 gap-4">
        <div className="card p-4">
          <h3 className="font-bold mb-2">{t('admin.byStatus')}</h3>
          <ul className="space-y-1.5">
            {Object.entries(s.listings_by_status).map(([k, v]) => (
              <li key={k} className="flex justify-between"><StatusPill status={k} /><b>{v}</b></li>
            ))}
          </ul>
        </div>
        <TopList title={t('admin.topListed')} rows={s.top_listed_crops} unit={t('admin.listingsUnit')} />
        <TopList title={t('admin.topBid')} rows={s.top_bid_crops} unit={t('admin.bidsUnit')} />
      </div>
    </div>
  )
}

function TopList({ title, rows, unit }) {
  const max = Math.max(1, ...rows.map((r) => r.count))
  return (
    <div className="card p-4">
      <h3 className="font-bold mb-2">{title}</h3>
      {!rows.length ? <p className="text-soil-600">{t('admin.none')}</p> : (
        <ol className="space-y-2">
          {rows.map((r, i) => (
            <li key={r.crop}>
              <div className="flex justify-between text-sm"><span>{i + 1}. {tName('crop', r.crop)}</span><b>{r.count} {unit}</b></div>
              <div className="h-2 rounded bg-soil-100"><div className="h-2 rounded bg-leaf-500" style={{ width: `${(r.count / max) * 100}%` }} /></div>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}

function UsersTable({ onChange }) {
  const [q, setQ] = useState('')
  const [label, setLabel] = useState('')
  const [deb, setDeb] = useState('')
  useEffect(() => { const id = setTimeout(() => setDeb(q), 300); return () => clearTimeout(id) }, [q])
  const params = new URLSearchParams()
  if (deb) params.set('q', deb)
  if (label) params.set('label', label)
  const { data, loading, error, reload } = useFetch(`/api/admin/users?${params}`)
  const [banning, setBanning] = useState(null)
  const [unbanError, setUnbanError] = useState(null)
  const unban = async (u) => {
    setUnbanError(null)
    try { await api(`/api/admin/users/${u.id}/unban`, { method: 'POST' }); reload(); onChange?.() } catch (e) { setUnbanError(e.message) }
  }

  return (
    <div className="space-y-3">
      <div className="card p-4 grid sm:grid-cols-[2fr_1fr] gap-3">
        <label><span className="label">{t('admin.searchUsers')}</span><input type="search" className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('admin.searchUsersPh')} /></label>
        <label><span className="label">{t('admin.filterLabel')}</span>
          <select className="input" value={label} onChange={(e) => setLabel(e.target.value)}>
            <option value="">{t('filter.any')}</option>
            {LABELS.map((l) => <option key={l} value={l}>{t(`label.${l}`)}</option>)}
          </select>
        </label>
      </div>
      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !data.length ? <EmptyState icon="👥" title={t('admin.noUsers')} /> : (
        <Table head={[t('profile.name'), t('admin.action'), t('auth.email'), t('profile.phone'), t('profile.location'), t('admin.label'), t('admin.listingsCol'), t('admin.bidsCol'), t('admin.spamBidder'), t('admin.spamFarmer'), t('wallet.title'), t('admin.joined')]}>
          {data.map((u) => (
            <tr key={u.id} className={u.is_banned ? 'bg-red-50' : ''}>
              <td className="font-semibold">{u.name} {u.is_admin && <span className="chip bg-harvest-400 text-soil-900 ml-1">{t('nav.admin')}</span>}
                {u.is_banned && <><StatusPill status="banned" label={t('admin.banned')} /><p className="text-xs text-red-800 font-normal max-w-[14rem]">{u.ban_reason}</p></>}
              </td>
              <td className="whitespace-nowrap">
                {u.is_admin ? '—' : u.is_banned
                  ? <button className="btn-outline btn-sm" onClick={() => unban(u)} data-confirm={`unban ${u.name}`}>{t('admin.unban')}</button>
                  : <button className="btn-danger btn-sm" onClick={() => setBanning(u)}>🚫 {t('admin.ban')}</button>}
              </td>
              <td className="whitespace-nowrap">{u.email}</td>
              <td className="whitespace-nowrap">{u.phone}</td>
              <td className="min-w-[12rem]">{u.location}</td>
              <td><span className="chip bg-leaf-100 text-leaf-800 whitespace-nowrap">{t(`label.${u.label}`)}</span></td>
              <td className="text-center">{u.listings}</td>
              <td className="text-center">{u.bids}</td>
              <td className="text-center whitespace-nowrap">{u.spam_bidder != null ? `${u.spam_bidder}%` : '—'}</td>
              <td className="text-center whitespace-nowrap">{u.spam_farmer != null ? `${u.spam_farmer}%` : '—'}</td>
              <td className="text-right whitespace-nowrap">{rupees(u.wallet)}</td>
              <td className="whitespace-nowrap">{dateOnly(u.joined)}</td>
            </tr>
          ))}
        </Table>
      )}
      {unbanError && <Notice kind="error">{unbanError}</Notice>}
      <BanModal user={banning} onClose={() => setBanning(null)} onDone={() => { setBanning(null); reload(); onChange?.() }} />
    </div>
  )
}

/** Ban: block sign-in, cancel live listings, withdraw live bids. A reason is required. */
function BanModal({ user, onClose, onDone }) {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  useEffect(() => { setReason(''); setError(null) }, [user])
  const ban = async (e) => {
    e.preventDefault()
    if (reason.trim().length < 5) { setError(t('admin.banReasonError')); return }
    setBusy(true); setError(null)
    try { await api(`/api/admin/users/${user.id}/ban`, { method: 'POST', body: { reason: reason.trim() } }); onDone() } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <Modal open={Boolean(user)} onClose={onClose} title={user ? t('admin.banTitle', { name: user.name }) : ''}>
      <form onSubmit={ban} className="space-y-4" noValidate>
        <p className="text-soil-700">{t('admin.banEffects')}</p>
        <Field label={t('admin.banReason')} htmlFor="banreason" error={error} required>
          <textarea id="banreason" rows={3} className="input" maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
        <div className="flex gap-3 justify-end">
          <button type="button" className="btn-ghost" onClick={onClose}>{t('common.cancel')}</button>
          <button className="btn-danger" disabled={busy} data-confirm="ban this user">{busy && <Spinner className="h-5 w-5" />} 🚫 {t('admin.ban')}</button>
        </div>
      </form>
    </Modal>
  )
}

/** Escrow disputes: read both sides, then release, refund or split the held money. */
function DisputesAdmin({ onChange }) {
  const { data, loading, error, reload } = useFetch('/api/admin/disputes')
  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.length) return <EmptyState icon="⚖️" title={t('admin.noDisputes')} />
  return (
    <div className="space-y-4">
      {data.map((p) => <DisputeCard key={p.id} p={p} onDone={() => { reload(); onChange?.() }} />)}
    </div>
  )
}

function DisputeCard({ p, onDone }) {
  const d = p.dispute
  const open = d.status === 'open'
  const [outcome, setOutcome] = useState(null)
  const [refund, setRefund] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [showLog, setShowLog] = useState(false)
  const refundN = Number(refund) || 0
  const decide = async () => {
    setBusy(true); setError(null)
    try {
      await api(`/api/admin/disputes/${d.id}/resolve`, { method: 'POST', body: { outcome, refund_amount: outcome === 'partial' ? refundN : 0, note } })
      setOutcome(null); onDone()
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const party = (title, c) => (
    <div className="rounded-xl bg-soil-50 p-3 text-sm">
      <p className="text-xs uppercase tracking-wide text-soil-600">{title}</p>
      <p className="font-bold">{c.name}</p><p>📞 {c.phone}</p><p className="truncate">✉️ {c.email}</p>
    </div>
  )
  return (
    <article className={`card p-5 space-y-3 ${open ? 'border-2 border-red-200' : ''}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-bold">{tName('crop', p.crop_name)} · {perKg(p.price_per_kg)} × {kg(p.quantity_kg)} = {rupees(p.amount)}</h3>
        <StatusPill status={p.status} label={t(`escrow.status.${p.status}`)} />
      </div>
      <p className="text-sm text-soil-600">{t('admin.disputeOpened', { when: dateTime(d.created_at) })} · <Link to={`/listings/${p.listing_id}`} className="underline">{t('admin.openListing')}</Link></p>
      <div className="grid sm:grid-cols-2 gap-3">{party(t('admin.buyer'), p.buyer_contact)}{party(t('admin.farmer'), p.farmer_contact)}</div>
      <DisputeDetails d={d} />
      {!open && <p className="text-sm">{t('escrow.refundedToBuyer')}: <b>{rupees(p.refunded)}</b> · {t('escrow.releasedToFarmer')}: <b>{rupees(p.released)}</b></p>}
      <button type="button" className="btn-ghost btn-sm" onClick={() => setShowLog((v) => !v)}>{showLog ? '▲' : '▼'} {t('escrow.viewTransaction')}</button>
      {showLog && (
        <ol className="border-l-4 border-leaf-200 pl-4 space-y-1 text-sm">
          {p.events.map((e, i) => <li key={i}><b>{t(`escrow.status.${e.status}`)}</b> · {dateTime(e.at)} · {e.note}</li>)}
        </ol>
      )}
      {open && (
        <div className="grid sm:grid-cols-3 gap-2">
          <button className="btn-primary btn-sm" onClick={() => setOutcome('release')}>✅ {t('admin.releaseFull')}</button>
          <button className="btn-danger btn-sm" onClick={() => setOutcome('refund')}>↩️ {t('admin.refundFull')}</button>
          <button className="btn-accent btn-sm" onClick={() => setOutcome('partial')}>⚖️ {t('admin.partial')}</button>
        </div>
      )}
      <Modal open={Boolean(outcome)} onClose={() => setOutcome(null)} title={outcome ? t(`admin.${outcome === 'release' ? 'releaseFull' : outcome === 'refund' ? 'refundFull' : 'partial'}`) : ''}>
        <div className="space-y-4">
          {outcome === 'release' && <p>{t('admin.releaseConfirm', { amount: rupees(p.amount), name: p.farmer.name })}</p>}
          {outcome === 'refund' && <p>{t('admin.refundConfirm', { amount: rupees(p.amount), name: p.buyer.name })}</p>}
          {outcome === 'partial' && (
            <>
              <Field label={t('admin.refundAmount', { max: rupees(p.amount) })} htmlFor={`refund-${d.id}`}>
                <input id={`refund-${d.id}`} className="input" inputMode="decimal" value={refund} onChange={(e) => setRefund(e.target.value.replace(/[^\d.]/g, ''))} />
              </Field>
              <dl className="rounded-xl bg-soil-50 divide-y divide-soil-100 text-sm">
                <div className="flex justify-between px-3 py-2"><dt>{t('escrow.original')}</dt><dd className="font-bold">{rupees(p.amount)}</dd></div>
                <div className="flex justify-between px-3 py-2"><dt>{t('escrow.refundedToBuyer')}</dt><dd className="font-bold">{rupees(refundN)}</dd></div>
                <div className="flex justify-between px-3 py-2"><dt>{t('escrow.releasedToFarmer')}</dt><dd className="font-bold">{rupees(Math.max(0, p.amount - refundN))}</dd></div>
              </dl>
            </>
          )}
          <Field label={t('admin.decisionNote')} htmlFor={`note-${d.id}`}>
            <input id={`note-${d.id}`} className="input" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
          </Field>
          {error && <Notice kind="error">{error}</Notice>}
          <div className="flex gap-3 justify-end">
            <button className="btn-ghost" onClick={() => setOutcome(null)}>{t('common.cancel')}</button>
            <button className="btn-primary" disabled={busy} onClick={decide} data-confirm="settle this dispute">{busy && <Spinner className="h-5 w-5 text-white" />} {t('common.confirm')}</button>
          </div>
        </div>
      </Modal>
    </article>
  )
}

function ListingsTable() {
  const { data, loading, error, reload } = useFetch('/api/admin/listings')
  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.length) return <EmptyState title={t('admin.noListings')} />
  return (
    <Table head={[t('sellForm.crop'), t('admin.seller'), t('card.qty'), t('card.base'), t('card.topOffer'), t('admin.status'), t('admin.closing')]}>
      {data.map((l) => (
        <tr key={l.id}>
          <td className="font-semibold"><Link className="underline text-leaf-800" to={`/listings/${l.id}`}>{l.crop_name}</Link></td>
          <td>{l.farmer_name}</td>
          <td className="whitespace-nowrap">{kg(l.quantity_kg)}</td>
          <td className="whitespace-nowrap">{perKg(l.base_price)}</td>
          <td className="whitespace-nowrap">{l.top_offer ? `${rupees(l.top_offer.total)} (${perKg(l.top_offer.amount)} × ${kg(l.top_offer.quantity_kg)})` : '—'}</td>
          <td><StatusPill status={l.status} /></td>
          <td className="whitespace-nowrap">{dateTime(l.closes_at)}</td>
        </tr>
      ))}
    </Table>
  )
}

function Table({ head, children }) {
  return (
    <div className="card overflow-x-auto">
      <table className="w-full text-sm [&_td]:px-3 [&_td]:py-2.5 [&_th]:px-3 [&_th]:py-2.5">
        <thead className="bg-leaf-50 text-left text-soil-700"><tr>{head.map((h) => <th key={h} className="whitespace-nowrap">{h}</th>)}</tr></thead>
        <tbody className="divide-y divide-soil-100">{children}</tbody>
      </table>
    </div>
  )
}

// ---------------------------------------------------------------- AgriMart

const EMPTY_PRODUCT = { name: '', category: '', brand: '', price: '', stock: '' }

function ProductsAdmin({ onChange }) {
  const { config } = useIdentity()
  const { data, loading, error, reload } = useFetch('/api/admin/products')
  const [editing, setEditing] = useState(null) // product being edited, or null for "add"
  const [removing, setRemoving] = useState(null)
  const [q, setQ] = useState('')
  const [message, setMessage] = useState(null)
  const done = (msg) => { setMessage(msg); setEditing(null); reload(); onChange?.() }

  const term = q.trim().toLowerCase()
  const rows = (data?.products || []).filter((p) => !term || p.name.toLowerCase().includes(term) || p.brand.toLowerCase().includes(term))
  return (
    <div className="space-y-4">
      {message && <Notice kind="success">✅ {message}</Notice>}
      <ProductForm key={editing?.id ?? 'new'} product={editing} categories={config.product_categories}
        onSaved={(p) => done(editing ? t('admin.pSaved') : t('admin.pAdded', { name: p.name }))} onCancel={() => setEditing(null)} />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-xl font-bold">{t('admin.products')} {data && <span className="text-soil-500 font-normal">({data.products.length})</span>}</h2>
        <label className="w-full sm:w-72"><span className="sr-only">{t('admin.pSearch')}</span>
          <input type="search" className="input" placeholder={t('admin.pSearch')} value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
      </div>
      {loading ? <Loading /> : error ? <ErrorState error={error} onRetry={reload} /> : !rows.length ? <EmptyState icon="📦" title={t('admin.noProducts')} /> : (
        <Table head={[t('admin.colProduct'), t('admin.pCategory'), t('admin.pBrand'), t('admin.colPrice'), t('admin.colStock'), '']}>
          {rows.map((p) => (
            <tr key={p.id}>
              <td className="min-w-[14rem]"><div className="flex items-center gap-2"><img src={p.photo_url} alt="" className="w-10 h-10 rounded-lg object-cover bg-soil-50" /><span className="font-semibold">{p.name}</span></div></td>
              <td>{config.product_categories[p.category] || p.category}</td>
              <td className="whitespace-nowrap">{p.brand}</td>
              <td className="whitespace-nowrap">{rupees(p.price)}</td>
              <td className={`text-center ${p.stock === 0 ? 'text-red-700 font-bold' : ''}`}>{p.stock}</td>
              <td className="whitespace-nowrap text-right">
                <button className="btn-ghost btn-sm" onClick={() => { setMessage(null); setEditing(p); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>{t('admin.pEdit')}</button>
                <button className="btn-ghost btn-sm text-red-700" onClick={() => setRemoving(p)}>{t('admin.pRemove')}</button>
              </td>
            </tr>
          ))}
        </Table>
      )}
      <Confirm open={!!removing} title={t('admin.pRemove')} body={removing && t('admin.pRemoveConfirm', { name: removing.name })}
        onCancel={() => setRemoving(null)}
        onConfirm={async () => { await api(`/api/admin/products/${removing.id}`, { method: 'DELETE' }); setRemoving(null); setMessage(null); reload(); onChange?.() }} />
    </div>
  )
}

function ProductForm({ product, categories, onSaved, onCancel }) {
  const { config } = useIdentity()
  const [form, setForm] = useState(product ? { name: product.name, category: product.category, brand: product.brand, price: String(product.price), stock: String(product.stock) } : EMPTY_PRODUCT)
  const [photo, setPhoto] = useState(null)
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (form.name.trim().length < 2) errs.name = t('admin.pNameError')
    if (!form.category) errs.category = t('admin.pCategoryError')
    if (!form.brand.trim()) errs.brand = t('admin.pBrandError')
    if (!(Number(form.price) > 0)) errs.price = t('admin.pPriceError')
    if (!/^\d+$/.test(form.stock.trim())) errs.stock = t('admin.pStockError')
    if (!product && !photo) errs.photo = t('admin.pPhotoError')
    setErrors(errs); setFormError(null)
    if (Object.keys(errs).length) { setFormError(t('error.checkFields')); return }
    const fd = new FormData()
    Object.entries(form).forEach(([k, v]) => fd.append(k, v.trim()))
    if (photo) fd.append('photo', photo)
    setBusy(true)
    try {
      const saved = await api(product ? `/api/admin/products/${product.id}` : '/api/admin/products', { method: 'POST', form: fd })
      if (!product) { setForm(EMPTY_PRODUCT); setPhoto(null); e.target.reset() }
      onSaved(saved)
    } catch (err) { setErrors(err.fields || {}); setFormError(err.message) } finally { setBusy(false) }
  }

  return (
    <form className="card p-4 sm:p-5 space-y-4" onSubmit={submit} noValidate>
      <h2 className="text-xl font-bold">{product ? t('admin.editProduct') : t('admin.addProduct')}</h2>
      <div className="grid sm:grid-cols-2 gap-4">
        <Field label={t('admin.pName')} htmlFor="p-name" error={errors.name} required>
          <input id="p-name" className={`input ${errors.name ? 'input-error' : ''}`} maxLength={80} value={form.name} onChange={set('name')} placeholder={t('admin.pNamePh')} />
        </Field>
        <Field label={t('admin.pCategory')} htmlFor="p-category" error={errors.category} required>
          <select id="p-category" className={`input ${errors.category ? 'input-error' : ''}`} value={form.category} onChange={set('category')}>
            <option value="">{t('admin.pChoose')}</option>
            {Object.entries(categories).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </Field>
        <Field label={t('admin.pBrand')} htmlFor="p-brand" error={errors.brand} required>
          <input id="p-brand" className={`input ${errors.brand ? 'input-error' : ''}`} maxLength={60} value={form.brand} onChange={set('brand')} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label={t('admin.pPrice')} htmlFor="p-price" error={errors.price} required>
            <input id="p-price" type="number" inputMode="decimal" min="1" step="0.01" className={`input ${errors.price ? 'input-error' : ''}`} value={form.price} onChange={set('price')} />
          </Field>
          <Field label={t('admin.pStock')} htmlFor="p-stock" error={errors.stock} required>
            <input id="p-stock" type="number" inputMode="numeric" min="0" step="1" className={`input ${errors.stock ? 'input-error' : ''}`} value={form.stock} onChange={set('stock')} />
          </Field>
        </div>
        <Field label={t('admin.pPhoto')} htmlFor="p-photo" error={errors.photo} hint={product ? t('admin.pPhotoKeep') : t('sellForm.photoHint', { mb: config.max_upload_mb })} required={!product}>
          <input id="p-photo" type="file" accept={ALLOWED_IMAGE_TYPES.join(',')} className="input py-2" onChange={(e) => setPhoto(e.target.files?.[0] || null)} />
        </Field>
        {product && <div className="flex items-center gap-3"><img src={product.photo_url} alt="" className="w-16 h-16 rounded-xl object-cover" /><span className="text-sm text-soil-600">{product.name}</span></div>}
      </div>
      {formError && <Notice kind="error">{formError}</Notice>}
      <div className="flex flex-wrap gap-3">
        <button className="btn-primary" disabled={busy} data-confirm={product ? 'save changes to this product' : 'add this product to AgriMart'}>{busy && <Spinner className="h-5 w-5 text-white" />} {product ? t('admin.pUpdate') : t('admin.pSave')}</button>
        {product && <button type="button" className="btn-ghost" onClick={onCancel}>{t('common.cancel')}</button>}
      </div>
    </form>
  )
}

function OrdersAdmin() {
  const { data, loading, error, reload } = useFetch('/api/admin/orders')
  const [cancelling, setCancelling] = useState(null)
  const [actionError, setActionError] = useState(null)
  const setStatus = async (o, status) => {
    setActionError(null)
    try { await api(`/api/admin/orders/${o.id}/status`, { method: 'POST', body: { status } }); reload() } catch (e) { setActionError(e.message) }
  }
  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data.length) return <EmptyState icon="🧾" title={t('admin.noOrders')} />
  return (
    <div className="space-y-3">
      {actionError && <Notice kind="error">{actionError}</Notice>}
      <Table head={[t('admin.colOrder'), t('admin.colDate'), t('admin.colBuyer'), t('admin.colProduct'), t('admin.colQty'), t('admin.colTotal'), t('admin.colAddress'), t('admin.status'), '']}>
        {data.map((o) => (
          <tr key={o.id}>
            <td className="font-semibold whitespace-nowrap">#{o.id}</td>
            <td className="whitespace-nowrap">{dateTime(o.created_at)}</td>
            <td className="whitespace-nowrap"><span className="font-semibold">{o.buyer.name}</span><br /><a className="underline text-leaf-800" href={`tel:${o.buyer.phone}`}>{o.buyer.phone}</a></td>
            <td className="min-w-[12rem]">{o.product.name}</td>
            <td className="text-center">{o.quantity}</td>
            <td className="whitespace-nowrap"><b>{rupees(o.total)}</b>{o.coupon_code && <><br /><span className="text-xs text-leaf-800">🎁 {o.coupon_code} −{rupees(o.discount)}</span></>}</td>
            <td className="min-w-[12rem]">{o.address}</td>
            <td><StatusPill status={orderStatus(o.status)} /></td>
            <td className="whitespace-nowrap text-right">
              {o.status === 'placed' && (
                <>
                  <button className="btn-primary btn-sm" onClick={() => setStatus(o, 'delivered')} data-confirm="mark this order delivered">{t('admin.markDelivered')}</button>
                  <button className="btn-ghost btn-sm text-red-700" onClick={() => setCancelling(o)}>{t('admin.cancelOrder')}</button>
                </>
              )}
            </td>
          </tr>
        ))}
      </Table>
      <Confirm open={!!cancelling} title={t('admin.cancelOrder')} body={cancelling && t('admin.cancelConfirm', { id: cancelling.id })}
        onCancel={() => setCancelling(null)} onConfirm={async () => { await setStatus(cancelling, 'cancelled'); setCancelling(null) }} />
    </div>
  )
}

function Confirm({ open, title, body, onConfirm, onCancel }) {
  const [busy, setBusy] = useState(false)
  return (
    <Modal open={open} onClose={onCancel} title={title}>
      <p className="text-soil-800">{body}</p>
      <div className="flex gap-3 justify-end mt-5">
        <button className="btn-ghost" onClick={onCancel}>{t('common.cancel')}</button>
        <button className="btn-danger" disabled={busy} data-confirm={title} onClick={async () => { setBusy(true); try { await onConfirm() } finally { setBusy(false) } }}>
          {busy && <Spinner className="h-5 w-5" />} {t('common.confirm')}
        </button>
      </div>
    </Modal>
  )
}
