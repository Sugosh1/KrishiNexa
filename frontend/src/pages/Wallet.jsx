import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { EmptyState, ErrorState, Field, Loading, Notice, PageHeader, Spinner } from '../components/ui.jsx'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t } from '../i18n/index.js'
import { dateTime, rupees } from '../lib/format.js'

const QUICK = [100, 500, 1000, 5000, 10000]

/** Mock wallet: add money or withdraw (no bank, no checks), see the balance and every movement. */
export default function Wallet() {
  const { refreshMe } = useIdentity()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const back = params.get('back')
  const { data, setData, loading, error, reload } = useFetch('/api/wallet')
  const [mode, setMode] = useState('deposit')
  const [amount, setAmount] = useState(params.get('add') || '')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const [fieldError, setFieldError] = useState(null)

  if (loading) return <Loading />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const submit = async (e) => {
    e.preventDefault()
    const n = Number(amount)
    setMsg(null)
    if (!amount || !Number.isFinite(n) || n < 1) { setFieldError(t('wallet.amountError')); return }
    if (mode === 'withdraw' && n > data.balance) { setFieldError(t('wallet.tooMuch', { balance: rupees(data.balance) })); return }
    setFieldError(null); setBusy(true)
    try {
      const w = await api(`/api/wallet/${mode}`, { method: 'POST', body: { amount: n } })
      setData(w); refreshMe(); setAmount('')
      setMsg(t(mode === 'deposit' ? 'wallet.added' : 'wallet.withdrawn', { amount: rupees(n) }))
      if (mode === 'deposit' && back) navigate(back)
    } catch (err) { setFieldError(err.message) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-5 max-w-3xl">
      <PageHeader title={`👛 ${t('wallet.title')}`}><Link to="/payments" className="btn-outline btn-sm">🔒 {t('payments.title')}</Link></PageHeader>
      <Notice>ℹ️ {t('wallet.mock')}</Notice>

      <section className="grid sm:grid-cols-3 gap-3">
        <div className="card p-4 sm:col-span-1 bg-leaf-800 text-white border-leaf-800">
          <p className="text-sm text-leaf-100">{t('wallet.balance')}</p>
          <p className="text-3xl font-extrabold" data-testid="wallet-balance">{rupees(data.balance)}</p>
        </div>
        <div className="card p-4">
          <p className="text-sm text-soil-600">{t('wallet.heldByMe')}</p>
          <p className="text-xl font-bold">{rupees(data.held_by_me)}</p>
        </div>
        <div className="card p-4">
          <p className="text-sm text-soil-600">{t('wallet.comingToMe')}</p>
          <p className="text-xl font-bold">{rupees(data.coming_to_me)}</p>
        </div>
      </section>

      <form onSubmit={submit} className="card p-5 space-y-4" noValidate>
        <div role="tablist" className="grid grid-cols-2 gap-2">
          {['deposit', 'withdraw'].map((m) => (
            <button key={m} type="button" role="tab" aria-selected={mode === m} onClick={() => { setMode(m); setFieldError(null); setMsg(null) }}
              className={mode === m ? 'btn-primary' : 'btn-outline'}>{m === 'deposit' ? `➕ ${t('wallet.add')}` : `➖ ${t('wallet.withdraw')}`}</button>
          ))}
        </div>
        <Field label={t('wallet.amount')} htmlFor="wamount" error={fieldError}>
          <input id="wamount" className={`input ${fieldError ? 'input-error' : ''}`} inputMode="decimal" value={amount}
            onChange={(e) => setAmount(e.target.value.replace(/[^\d.]/g, ''))} placeholder="₹" />
        </Field>
        <div className="flex flex-wrap gap-2">
          {QUICK.map((q) => <button key={q} type="button" className="btn-ghost btn-sm border border-soil-200" onClick={() => setAmount(String(q))}>{rupees(q)}</button>)}
        </div>
        <button className="btn-accent w-full" disabled={busy} data-confirm={mode === 'withdraw' ? 'withdraw money from the wallet' : undefined}>
          {busy && <Spinner className="h-5 w-5" />} {mode === 'deposit' ? t('wallet.addNow') : t('wallet.withdrawNow')}
        </button>
        {msg && <Notice kind="success">✅ {msg}</Notice>}
        {back && <Link to={back} className="btn-ghost btn-sm">← {t('wallet.backToDeal')}</Link>}
      </form>

      <section className="card p-5">
        <h2 className="text-xl font-bold mb-3">{t('wallet.history')}</h2>
        {!data.txns.length ? <EmptyState icon="👛" title={t('wallet.noHistory')} /> : (
          <ul className="divide-y divide-soil-100">
            {data.txns.map((x) => (
              <li key={x.id} className="py-2.5 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold">{t(`wallet.kind.${x.kind}`)}</p>
                  <p className="text-sm text-soil-600 truncate">{x.note} · {dateTime(x.created_at)}</p>
                </div>
                <div className="text-right shrink-0">
                  <p className={`font-bold ${x.amount >= 0 ? 'text-leaf-700' : 'text-red-700'}`}>{x.amount >= 0 ? '+' : '−'}{rupees(Math.abs(x.amount))}</p>
                  <p className="text-xs text-soil-500">{t('wallet.after', { amount: rupees(x.balance_after) })}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
