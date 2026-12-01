import { useState } from 'react'
import { download } from '../api.js'
import { t } from '../i18n/index.js'
import { Spinner } from './ui.jsx'

/** Downloads the PDF invoice of a completed deal (farmer or buyer only; the server checks). */
export default function InvoiceButton({ listingId, className = 'btn-outline btn-sm' }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const get = async (e) => {
    e.preventDefault()
    e.stopPropagation()
    setBusy(true); setError(null)
    try { await download(`/api/listings/${listingId}/invoice`, `invoice-${listingId}.pdf`) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <span className="block">
      <button type="button" className={className} onClick={get} disabled={busy}>
        {busy ? <Spinner className="h-4 w-4" /> : '🧾'} {t('invoice.download')}
      </button>
      {error && <span className="field-error block">{error}</span>}
    </span>
  )
}
