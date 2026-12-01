import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { isValidEmail, isValidPhone, passwordProblem } from '../lib/format.js'
import { t } from '../i18n/index.js'
import { Field, Modal, Spinner } from './ui.jsx'

const EMPTY = { name: '', phone: '', location: '', email: '', password: '' }

/** Sign in (email + password) or create an account. Opened from the header or before a sale, bid or order. */
export default function AuthModal() {
  const { auth, closeAuth, switchAuth, completeAuth, config } = useIdentity()
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const [show, setShow] = useState(false)
  const signup = auth === 'signup'

  useEffect(() => { if (auth) { setErrors({}); setShow(false) } }, [auth])
  useEffect(() => { if (!auth) setForm(EMPTY) }, [auth])

  const set = (k) => (e) => { setForm((f) => ({ ...f, [k]: e.target.value })); setErrors((x) => ({ ...x, [k]: undefined, form: undefined })) }

  const check = () => {
    const errs = {}
    if (!isValidEmail(form.email)) errs.email = t('auth.emailError')
    if (signup) {
      if (form.name.trim().length < 2) errs.name = t('details.nameError')
      if (!isValidPhone(form.phone)) errs.phone = t('details.phoneError')
      if (form.location.trim().length < 2) errs.location = t('details.locationError')
      const p = passwordProblem(form.password, config.password_min_length)
      if (p) errs.password = t(p, { n: config.password_min_length })
    } else if (!form.password) errs.password = t('auth.passwordMissing')
    return errs
  }

  const submit = async (e) => {
    e.preventDefault()
    const errs = check()
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    try {
      const body = signup ? form : { email: form.email, password: form.password }
      completeAuth(await api(signup ? '/api/auth/signup' : '/api/auth/login', { method: 'POST', body }))
    } catch (err) {
      if (err.extra?.code === 'bad_login') setErrors({ form: t('auth.badLogin') })
      else setErrors(Object.keys(err.fields || {}).length ? err.fields : { form: err.message })
    } finally { setBusy(false) }
  }

  const cls = (k) => `input ${errors[k] ? 'input-error' : ''}`
  return (
    <Modal open={Boolean(auth)} onClose={closeAuth} title={signup ? t('auth.signUpTitle') : t('auth.signInTitle')}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <p className="text-soil-700">{signup ? t('auth.signUpIntro') : t('auth.signInIntro')}</p>
        {signup && (
          <>
            <Field label={t('details.name')} htmlFor="aname" error={errors.name} hint={t('details.nameHint')} required>
              <input id="aname" className={cls('name')} maxLength={40} value={form.name} onChange={set('name')} autoComplete="nickname" aria-invalid={Boolean(errors.name)} />
            </Field>
            <Field label={t('details.location')} htmlFor="aloc" error={errors.location} hint={t('details.locationHint')} required>
              <input id="aloc" className={cls('location')} maxLength={160} value={form.location} onChange={set('location')} autoComplete="address-level2" aria-invalid={Boolean(errors.location)} />
            </Field>
            <Field label={t('details.phone')} htmlFor="aphone" error={errors.phone} hint={t('details.phoneHint')} required>
              <input id="aphone" className={cls('phone')} inputMode="numeric" maxLength={10} placeholder="9876543210" value={form.phone} onChange={set('phone')} autoComplete="tel-national" aria-invalid={Boolean(errors.phone)} />
            </Field>
          </>
        )}
        <Field label={t('auth.email')} htmlFor="aemail" error={errors.email} hint={signup ? t('auth.emailHint') : null} required>
          <input id="aemail" type="email" className={cls('email')} maxLength={120} placeholder="yourname@gmail.com" value={form.email} onChange={set('email')} autoComplete="email" aria-invalid={Boolean(errors.email)} />
        </Field>
        <Field label={t('auth.password')} htmlFor="apass" error={errors.password} hint={signup ? t('auth.passwordHint', { n: config.password_min_length }) : null} required>
          <div className="relative">
            <input id="apass" type={show ? 'text' : 'password'} className={`${cls('password')} pr-20`} maxLength={128} value={form.password} onChange={set('password')}
              autoComplete={signup ? 'new-password' : 'current-password'} aria-invalid={Boolean(errors.password)} />
            <button type="button" className="absolute right-2 top-1/2 -translate-y-1/2 btn-ghost btn-sm" onClick={() => setShow((v) => !v)} aria-pressed={show}>
              {show ? t('auth.hide') : t('auth.show')}
            </button>
          </div>
        </Field>
        {errors.form && <p className="field-error" role="alert">{errors.form}</p>}
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner className="h-5 w-5 text-white" />} {signup ? t('auth.signUpButton') : t('auth.signInButton')}</button>
        <p className="text-sm text-soil-700 text-center">
          {signup ? t('auth.haveAccount') : t('auth.newHere')}{' '}
          <button type="button" className="underline font-semibold text-leaf-800" onClick={() => switchAuth(signup ? 'signin' : 'signup')}>
            {signup ? t('auth.signInLink') : t('auth.signUpLink')}
          </button>
        </p>
      </form>
    </Modal>
  )
}
