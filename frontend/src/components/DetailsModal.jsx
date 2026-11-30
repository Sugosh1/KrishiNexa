import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { isValidPhone } from '../lib/format.js'
import { t } from '../i18n/index.js'
import { Field, Modal, Spinner } from './ui.jsx'

/** Asked once, before the first sale or bid. The name becomes the user name and must not be taken. */
export default function DetailsModal() {
  const { details, closeDetails, completeIdentity } = useIdentity()
  const [form, setForm] = useState({ name: '', phone: '', location: '' })
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (details.open) {
      setForm({ name: details.defaults.name || '', phone: details.defaults.phone || '', location: details.defaults.location || '' })
      setErrors({})
    }
  }, [details])

  const set = (k) => (e) => { setForm((f) => ({ ...f, [k]: e.target.value })); setErrors((x) => ({ ...x, [k]: undefined, form: undefined })) }

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (form.name.trim().length < 2) errs.name = t('details.nameError')
    if (!isValidPhone(form.phone)) errs.phone = t('details.phoneError')
    if (form.location.trim().length < 2) errs.location = t('details.locationError')
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    try {
      completeIdentity(await api('/api/users', { method: 'POST', body: form }))
    } catch (err) {
      setErrors(Object.keys(err.fields || {}).length ? err.fields : { form: err.message })
    } finally { setBusy(false) }
  }

  const cls = (k) => `input ${errors[k] ? 'input-error' : ''}`
  return (
    <Modal open={details.open} onClose={closeDetails} title={t('details.title')}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <p className="text-soil-700">{t('details.intro')}</p>
        <Field label={t('details.name')} htmlFor="dname" error={errors.name} hint={t('details.nameHint')} required>
          <input id="dname" className={cls('name')} maxLength={40} value={form.name} onChange={set('name')} autoComplete="name" aria-invalid={Boolean(errors.name)} />
        </Field>
        <Field label={t('details.phone')} htmlFor="dphone" error={errors.phone} hint={t('details.phoneHint')} required>
          <input id="dphone" className={cls('phone')} inputMode="numeric" maxLength={10} placeholder="9876543210" value={form.phone} onChange={set('phone')} autoComplete="tel-national" aria-invalid={Boolean(errors.phone)} />
        </Field>
        <Field label={t('details.location')} htmlFor="dloc" error={errors.location} hint={t('details.locationHint')} required>
          <input id="dloc" className={cls('location')} maxLength={160} value={form.location} onChange={set('location')} aria-invalid={Boolean(errors.location)} />
        </Field>
        {errors.form && <p className="field-error">{errors.form}</p>}
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner className="h-5 w-5 text-white" />} {t('details.continue')}</button>
      </form>
    </Modal>
  )
}
