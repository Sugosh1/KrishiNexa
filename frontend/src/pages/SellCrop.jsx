import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { Field, Loading, Notice, PageHeader, Spinner } from '../components/ui.jsx'
import { ALLOWED_IMAGE_TYPES } from '../config.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useSuggestedPrice } from '../hooks/useSuggestedPrice.js'
import { t, tName } from '../i18n/index.js'
import { perKg, rupees, toLocalInput } from '../lib/format.js'

const DAY = 86400_000
const MINUTE = 60_000
const MIN_GRACE = 45_000 // the seconds spent submitting the form don't count against the minimum

export default function SellCrop() {
  const { user, config, requireIdentity } = useIdentity()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const relistId = params.get('relist')

  const [form, setForm] = useState(() => ({
    crop_name: '', custom_crop_name: '', quantity_kg: '', base_price: '',
    location: user?.location || '', closes_at: toLocalInput(new Date(Date.now() + 3 * DAY)), quality_grade: '',
  }))
  const [photo, setPhoto] = useState(null)
  const [preview, setPreview] = useState(null)
  const [reusePhoto, setReusePhoto] = useState(null)
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [prefilling, setPrefilling] = useState(Boolean(relistId))
  const cropForPrice = form.crop_name === 'Other' ? form.custom_crop_name : form.crop_name
  const suggestion = useSuggestedPrice(cropForPrice, form.location)

  // Relist: prefill from the old listing (photo is reused unless a new one is chosen).
  useEffect(() => {
    if (!relistId) return
    api(`/api/listings/${relistId}`).then((l) => {
      if (!l.is_owner) return
      const common = config.crops.includes(l.crop_name)
      setForm((f) => ({
        ...f, crop_name: common ? l.crop_name : 'Other', custom_crop_name: common ? '' : l.crop_name,
        quantity_kg: String(l.quantity_kg), base_price: String(l.base_price), location: l.location, quality_grade: l.quality_grade || '',
      }))
      setReusePhoto(l.photo_url)
    }).catch(() => {}).finally(() => setPrefilling(false))
  }, [relistId]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview])

  // Prefill the farmer's location from their saved details once we know who they are.
  useEffect(() => {
    if (user?.location) setForm((f) => (f.location ? f : { ...f, location: user.location }))
  }, [user])

  const limits = useMemo(() => {
    const now = Date.now()
    return { min: toLocalInput(new Date(now + config.min_auction_minutes * MINUTE)), max: toLocalInput(new Date(now + config.max_auction_days * DAY)) }
  }, [config.min_auction_minutes, config.max_auction_days])

  const set = (k) => (e) => { setForm((f) => ({ ...f, [k]: e.target.value })); setErrors((x) => ({ ...x, [k]: undefined })) }

  const onPhoto = (e) => {
    const file = e.target.files?.[0]
    setErrors((x) => ({ ...x, photo: undefined }))
    if (!file) return
    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) { setErrors((x) => ({ ...x, photo: t('sellForm.photoType') })); e.target.value = ''; return }
    if (file.size > config.max_upload_mb * 1024 * 1024) { setErrors((x) => ({ ...x, photo: t('sellForm.photoSize', { mb: config.max_upload_mb }) })); e.target.value = ''; return }
    setPhoto(file)
    setPreview(URL.createObjectURL(file))
  }

  const validate = () => {
    const e = {}
    if (!form.crop_name) e.crop_name = t('sellForm.cropError')
    if (form.crop_name === 'Other' && form.custom_crop_name.trim().length < 2) e.custom_crop_name = t('sellForm.customError')
    if (!(Number(form.quantity_kg) > 0)) e.quantity_kg = t('sellForm.qtyError')
    if (!(Number(form.base_price) > 0)) e.base_price = t('sellForm.priceError')
    if (!photo && !reusePhoto) e.photo = t('sellForm.photoError')
    if (form.location.trim().length < 2) e.location = t('sellForm.locationError')
    const closes = new Date(form.closes_at).getTime()
    const now = Date.now()
    if (!form.closes_at || Number.isNaN(closes)) e.closes_at = t('sellForm.closeError')
    else if (closes <= now) e.closes_at = t('sellForm.closeFuture')
    else if (closes < now + config.min_auction_minutes * MINUTE - MIN_GRACE) e.closes_at = t('sellForm.closeMin', { m: config.min_auction_minutes })
    else if (closes > now + config.max_auction_days * DAY + 5 * 60_000) e.closes_at = t('sellForm.closeMax', { d: config.max_auction_days })
    return e
  }

  const submit = (ev) => {
    ev.preventDefault()
    setFormError(null)
    const e = validate()
    setErrors(e)
    if (Object.keys(e).length) { document.querySelector('[aria-invalid="true"]')?.focus(); return }
    // Not signed in? Sign in (or create an account) first, then the crop is listed.
    requireIdentity(() => send())
  }

  const send = async () => {
    const fd = new FormData()
    Object.entries(form).forEach(([k, v]) => fd.append(k, k === 'closes_at' ? new Date(v).toISOString() : v))
    if (photo) fd.append('photo', photo)
    if (relistId) fd.append('relist_from', relistId)
    setBusy(true)
    try {
      const res = await api('/api/listings', { method: 'POST', form: fd })
      navigate(`/listings/${res.id}`, { state: { justCreated: true } })
    } catch (err) {
      setErrors(err.fields || {})
      setFormError(err.message)
    } finally { setBusy(false) }
  }

  if (prefilling) return <Loading />

  const inputCls = (k) => `input ${errors[k] ? 'input-error' : ''}`
  return (
    <div className="max-w-2xl mx-auto">
      <PageHeader title={relistId ? t('sellForm.relistTitle') : t('sellForm.title')} />
      <form onSubmit={submit} noValidate className="card p-5 sm:p-7 space-y-5">
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label={t('sellForm.crop')} htmlFor="crop" error={errors.crop_name} required>
            <select id="crop" className={inputCls('crop_name')} value={form.crop_name} onChange={set('crop_name')} aria-invalid={Boolean(errors.crop_name)}>
              <option value="">{t('sellForm.cropPh')}</option>
              {config.crops.map((c) => <option key={c} value={c}>{tName('crop', c)}</option>)}
              <option value="Other">{t('sellForm.other')}</option>
            </select>
          </Field>
          {form.crop_name === 'Other' && (
            <Field label={t('sellForm.customName')} htmlFor="custom" error={errors.custom_crop_name} required>
              <input id="custom" className={inputCls('custom_crop_name')} maxLength={60} value={form.custom_crop_name} onChange={set('custom_crop_name')} placeholder={t('sellForm.customPh')} aria-invalid={Boolean(errors.custom_crop_name)} />
            </Field>
          )}
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <Field label={t('sellForm.qty')} htmlFor="qty" error={errors.quantity_kg} required>
            <input id="qty" type="number" inputMode="decimal" min="0" step="any" className={inputCls('quantity_kg')} value={form.quantity_kg} onChange={set('quantity_kg')} placeholder="500" aria-invalid={Boolean(errors.quantity_kg)} />
          </Field>
          <Field label={t('sellForm.price')} htmlFor="price" error={errors.base_price} required>
            <div className="relative">
              <span className="absolute left-4 top-1/2 -translate-y-1/2 font-semibold text-soil-600">₹</span>
              <input id="price" type="number" inputMode="decimal" min="0" step="0.5" className={`${inputCls('base_price')} pl-8 pr-20`} value={form.base_price} onChange={set('base_price')} placeholder="20" aria-invalid={Boolean(errors.base_price)} />
              <span className="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-soil-600">{t('common.perKg')}</span>
            </div>
          </Field>
        </div>
        <SuggestedPrice crop={cropForPrice} {...suggestion}
          onUse={(v) => { setForm((f) => ({ ...f, base_price: String(v) })); setErrors((x) => ({ ...x, base_price: undefined })) }} />

        <Field label={t('sellForm.photo')} htmlFor="photo" error={errors.photo} hint={t('sellForm.photoHint', { mb: config.max_upload_mb })} required>
          <div className="flex items-center gap-4">
            <label htmlFor="photo" className={`w-28 h-28 shrink-0 rounded-xl border-2 border-dashed ${errors.photo ? 'border-red-600' : 'border-soil-300'} flex items-center justify-center overflow-hidden bg-soil-50 cursor-pointer`}>
              {preview || reusePhoto ? <img src={preview || reusePhoto} alt={t('sellForm.preview')} className="w-full h-full object-cover" /> : <span className="text-4xl" aria-hidden="true">📷</span>}
            </label>
            <div>
              <input id="photo" type="file" accept="image/jpeg,image/png,image/webp" onChange={onPhoto} className="block w-full text-sm file:btn-outline file:btn-sm file:mr-3" aria-invalid={Boolean(errors.photo)} />
              {reusePhoto && !photo && <p className="text-sm text-soil-600 mt-1">{t('sellForm.reusePhoto')}</p>}
            </div>
          </div>
        </Field>

        <Field label={t('sellForm.location')} htmlFor="loc" error={errors.location} hint={t('sellForm.locationHint')} required>
          <input id="loc" className={inputCls('location')} maxLength={160} value={form.location} onChange={set('location')} placeholder={t('sellForm.locationPh')} aria-invalid={Boolean(errors.location)} />
        </Field>

        <div className="grid sm:grid-cols-2 gap-4">
          <Field label={t('sellForm.closes')} htmlFor="closes" error={errors.closes_at} hint={t('sellForm.closesHint', { min: config.min_auction_minutes, max: config.max_auction_days })} required>
            <input id="closes" type="datetime-local" className={inputCls('closes_at')} min={limits.min} max={limits.max} value={form.closes_at} onChange={set('closes_at')} aria-invalid={Boolean(errors.closes_at)} />
          </Field>
          <Field label={t('sellForm.quality')} htmlFor="grade" error={errors.quality_grade}>
            <select id="grade" className={inputCls('quality_grade')} value={form.quality_grade} onChange={set('quality_grade')}>
              <option value="">{t('sellForm.qualityNone')}</option>
              {config.quality_grades.map((g) => <option key={g} value={g}>{tName('grade', g)}</option>)}
            </select>
          </Field>
        </div>

        {formError && <Notice kind="error">{formError}</Notice>}
        <button className="btn-primary w-full text-lg" disabled={busy} data-confirm="put this crop up for auction">
          {busy && <Spinner className="h-5 w-5 text-white" />} {t('sellForm.submit')}
        </button>
      </form>
    </div>
  )
}

/** ✨ Suggested base price: average of today's mandi prices for the crop in the farmer's state. */
function SuggestedPrice({ crop, loading, data, onUse }) {
  if (!crop || crop.trim().length < 2) {
    return <p className="text-sm text-soil-600 -mt-2">✨ {t('suggest.pickCrop')}</p>
  }
  if (loading && !data) return <p className="text-sm text-soil-600 -mt-2 flex items-center gap-2"><Spinner className="h-4 w-4" /> {t('suggest.loading')}</p>
  if (!data) return null
  if (!data.available) return <div className="-mt-2"><Notice>✨ {t('suggest.none', { crop: tName('crop', data.crop) })}</Notice></div>
  return (
    <div className="-mt-2 rounded-xl border-2 border-harvest-500 bg-harvest-400/15 p-4 space-y-2" aria-live="polite">
      <p className="font-semibold">✨ {t('suggest.title')}</p>
      <p className="text-2xl font-extrabold text-leaf-900">{perKg(data.price_per_kg)}</p>
      <p className="text-sm text-soil-800">
        {data.scope === 'state'
          ? t('suggest.basisState', { crop: tName('crop', data.crop), state: data.state, n: data.markets })
          : t('suggest.basisIndia', { crop: tName('crop', data.crop), state: data.state, n: data.markets })}
        {' '}{t('suggest.range', { min: rupees(data.min_per_kg), max: rupees(data.max_per_kg) })}
      </p>
      {data.source === 'sample' && <p className="text-sm font-semibold text-soil-800">⚠️ {t('suggest.sample')}</p>}
      <button type="button" className="btn-accent btn-sm" onClick={() => onUse(data.price_per_kg)}>{t('suggest.use')}</button>
    </div>
  )
}
