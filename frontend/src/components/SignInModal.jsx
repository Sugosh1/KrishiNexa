import { useEffect, useState } from 'react'
import { useIdentity } from '../context/IdentityContext.jsx'
import { t } from '../i18n/index.js'
import { Field, Modal, Spinner } from './ui.jsx'

/** Sign in as an existing user by user name only (prototype: no password yet). */
export default function SignInModal() {
  const { signInOpen, closeSignIn, signIn, openNewUser } = useIdentity()
  const [name, setName] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => { if (signInOpen) { setName(''); setError(null) } }, [signInOpen])

  const submit = async (e) => {
    e.preventDefault()
    if (name.trim().length < 2) { setError(t('signIn.nameError')); return }
    setBusy(true); setError(null)
    try { await signIn(name) } catch (err) { setError(err.status === 404 ? t('signIn.notFound', { name: name.trim() }) : err.message) } finally { setBusy(false) }
  }

  return (
    <Modal open={signInOpen} onClose={closeSignIn} title={t('signIn.title')}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <Field label={t('signIn.name')} htmlFor="sname" error={error} hint={t('signIn.hint')}>
          <input id="sname" className={`input ${error ? 'input-error' : ''}`} maxLength={40} value={name} onChange={(e) => { setName(e.target.value); setError(null) }} autoComplete="username" />
        </Field>
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner className="h-5 w-5 text-white" />} {t('signIn.button')}</button>
        <p className="text-sm text-soil-700 text-center">
          {t('signIn.newHere')} <button type="button" className="underline font-semibold text-leaf-800" onClick={openNewUser}>{t('signIn.newUser')}</button>
        </p>
      </form>
    </Modal>
  )
}
