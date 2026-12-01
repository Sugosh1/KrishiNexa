import { useEffect, useRef } from 'react'
import { t, tName } from '../i18n/index.js'

export function Spinner({ className = 'h-6 w-6' }) {
  return (
    <svg className={`animate-spin text-leaf-600 ${className}`} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" className="opacity-25" />
      <path d="M22 12a10 10 0 0 0-10-10" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
    </svg>
  )
}

export function Loading({ label }) {
  return (
    <div className="flex items-center justify-center gap-3 py-12 text-soil-700" role="status">
      <Spinner /> <span>{label || t('common.loading')}</span>
    </div>
  )
}

export function ErrorState({ error, onRetry }) {
  return (
    <div className="card p-6 text-center border-red-200 bg-red-50" role="alert">
      <p className="text-red-800 font-semibold">{error?.message || t('error.generic')}</p>
      {onRetry && <button className="btn-outline btn-sm mt-3" onClick={onRetry}>{t('common.retry')}</button>}
    </div>
  )
}

export function EmptyState({ icon = '🌾', title, children }) {
  return (
    <div className="card p-8 text-center">
      <div className="text-4xl mb-2" aria-hidden="true">{icon}</div>
      <p className="font-semibold text-lg text-soil-800">{title}</p>
      {children && <div className="mt-2 text-soil-600">{children}</div>}
    </div>
  )
}

export function QualityBadge({ grade }) {
  if (!grade) return null
  const high = grade === 'High Quality'
  return (
    <span className={`chip ${high ? 'bg-harvest-400 text-soil-900' : 'bg-soil-100 text-soil-800'}`}>
      {high ? '★ ' : ''}{tName('grade', grade)}
    </span>
  )
}

const STATUS_STYLE = {
  active: 'bg-leaf-100 text-leaf-800', closed: 'bg-soil-200 text-soil-800', deal_pending: 'bg-harvest-400 text-soil-900',
  sold: 'bg-leaf-700 text-white', cancelled: 'bg-gray-200 text-gray-700',
  leading: 'bg-leaf-600 text-white', outbid: 'bg-red-100 text-red-800', won: 'bg-leaf-700 text-white',
  backup: 'bg-harvest-400 text-soil-900', lost: 'bg-gray-200 text-gray-700', awaiting: 'bg-soil-200 text-soil-800',
  withdrawn: 'bg-gray-200 text-gray-700',
  placed: 'bg-harvest-400 text-soil-900', delivered: 'bg-leaf-700 text-white', order_cancelled: 'bg-gray-200 text-gray-700',
  available: 'bg-leaf-600 text-white', used: 'bg-gray-200 text-gray-700',
  AWAITING_PAYMENT: 'bg-amber-50 text-amber-900 border border-amber-300', PAYMENT_HELD: 'bg-leaf-600 text-white',
  DELIVERED: 'bg-leaf-100 text-leaf-800', COMPLETED: 'bg-leaf-700 text-white', DISPUTED: 'bg-red-600 text-white',
  REFUNDED: 'bg-gray-200 text-gray-700', PARTIALLY_SETTLED: 'bg-harvest-400 text-soil-900', CANCELLED: 'bg-gray-200 text-gray-700',
  banned: 'bg-red-700 text-white',
}
export function StatusPill({ status, label }) {
  return <span className={`chip ${STATUS_STYLE[status] || 'bg-gray-100'}`}>{label || t(`status.${status}`)}</span>
}

export function Field({ label, error, hint, htmlFor, children, required }) {
  return (
    <div>
      {label && (
        <label className="label" htmlFor={htmlFor}>
          {label} {required && <span className="text-red-700" aria-hidden="true">*</span>}
        </label>
      )}
      {children}
      {hint && !error && <p className="mt-1 text-sm text-soil-600">{hint}</p>}
      {error && <p className="field-error" role="alert">{error}</p>}
    </div>
  )
}

export function Modal({ open, onClose, title, children, wide }) {
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onClose?.()
    document.addEventListener('keydown', onKey)
    ref.current?.querySelector('input,button')?.focus()
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 p-0 sm:p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div ref={ref} role="dialog" aria-modal="true" aria-label={title}
        className={`bg-white w-full ${wide ? 'sm:max-w-2xl' : 'sm:max-w-md'} rounded-t-2xl sm:rounded-2xl shadow-xl max-h-[92vh] overflow-y-auto`}>
        <div className="flex items-center justify-between px-5 py-4 border-b border-soil-100">
          <h2 className="text-xl font-bold text-leaf-900">{title}</h2>
          {onClose && (
            <button className="btn-ghost btn-sm text-2xl leading-none" onClick={onClose} aria-label={t('common.close')}>×</button>
          )}
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  )
}

export function PageHeader({ title, children }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
      <h1 className="section-title">{title}</h1>
      {children}
    </div>
  )
}

export function Notice({ kind = 'info', children }) {
  const style = { info: 'bg-leaf-50 border-leaf-200 text-leaf-900', warn: 'bg-harvest-400/20 border-harvest-500 text-soil-900', error: 'bg-red-50 border-red-200 text-red-800', success: 'bg-leaf-100 border-leaf-300 text-leaf-900' }[kind]
  return <div className={`rounded-xl border-2 px-4 py-3 ${style}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div>
}
