import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { useIdentity } from '../context/IdentityContext.jsx'
import { useFetch } from '../hooks/useData.js'
import { t } from '../i18n/index.js'
import { rupees } from '../lib/format.js'
import Icon from './Icon.jsx'
import { Field, Modal, Notice, Spinner } from './ui.jsx'

/** "Buy now" for one product: quantity, delivery address, optional reward coupon. Cash on delivery. */
export default function BuyNowModal({ product, onClose, onBought }) {
  const { user, config } = useIdentity()
  const rewards = useFetch('/api/rewards')
  const [stock, setStock] = useState(product.stock)
  const max = Math.max(1, Math.min(stock, config.max_order_quantity))
  const [qty, setQty] = useState(1)
  const [address, setAddress] = useState(user?.location || '')
  const [couponId, setCouponId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [fieldError, setFieldError] = useState(null)
  const [done, setDone] = useState(null)

  const available = (rewards.data?.coupons || []).filter((c) => c.status === 'available')
  const coupon = available.find((c) => c.id === couponId)
  const subtotal = Math.round(product.price * qty * 100) / 100
  const discount = coupon ? Math.round(subtotal * coupon.percent) / 100 : 0
  const setQuantity = (n) => setQty(Math.min(max, Math.max(1, Number.isFinite(n) ? Math.floor(n) : 1)))

  const place = async (e) => {
    e.preventDefault()
    setError(null); setFieldError(null)
    if (address.trim().length < 5) { setFieldError(t('buy.addressError')); return }
    setBusy(true)
    try {
      const order = await api('/api/shop/orders', { method: 'POST', body: { product_id: product.id, quantity: qty, address, coupon_id: couponId } })
      setDone(order)
      onBought?.()
    } catch (err) {
      if (err.extra?.stock != null) { setStock(err.extra.stock); setQty((q) => Math.max(1, Math.min(q, err.extra.stock))) }
      setError(err.message)
      rewards.reload()
    } finally { setBusy(false) }
  }

  return (
    <Modal open onClose={onClose} title={t('buy.title')}>
      {done ? (
        <div className="space-y-4">
          <Notice kind="success">✅ {t('buy.done', { id: done.id, total: rupees(done.total) })}</Notice>
          <div className="flex flex-wrap gap-3">
            <Link to="/my-orders" className="btn-primary">{t('buy.viewOrders')}</Link>
            <button className="btn-ghost" onClick={onClose}>{t('buy.keepShopping')}</button>
          </div>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={place} noValidate>
          <div className="flex gap-3 items-center">
            <img src={product.photo_url} alt="" className="w-20 h-20 rounded-xl object-cover bg-soil-50 shrink-0" />
            <div className="min-w-0">
              <p className="font-bold leading-snug">{product.name}</p>
              <p className="text-sm text-soil-600">{product.brand}</p>
              <p className="font-semibold text-leaf-800">{rupees(product.price)}</p>
            </div>
          </div>

          <Field label={t('buy.quantity')} htmlFor="buy-qty" hint={t('buy.max', { n: max })}>
            <div className="flex items-center gap-2">
              <button type="button" className="btn-outline btn-sm w-12" onClick={() => setQuantity(qty - 1)} disabled={qty <= 1} aria-label={t('buy.less')}><Icon name="minus" /></button>
              <input id="buy-qty" type="number" inputMode="numeric" min="1" max={max} className="input w-24 text-center"
                value={qty} onChange={(e) => setQuantity(parseInt(e.target.value, 10))} />
              <button type="button" className="btn-outline btn-sm w-12" onClick={() => setQuantity(qty + 1)} disabled={qty >= max} aria-label={t('buy.more')}><Icon name="plus" /></button>
            </div>
          </Field>

          <Field label={t('buy.address')} htmlFor="buy-address" hint={t('buy.addressHint')} error={fieldError} required>
            <textarea id="buy-address" rows={2} maxLength={200} className={`input ${fieldError ? 'input-error' : ''}`}
              value={address} onChange={(e) => setAddress(e.target.value)} />
          </Field>

          <fieldset>
            <legend className="label">{t('buy.coupon')}</legend>
            {available.length ? (
              <div className="space-y-2">
                {[null, ...available.map((c) => c.id)].map((id) => {
                  const c = available.find((x) => x.id === id)
                  return (
                    <label key={id ?? 'none'} className={`flex items-center gap-3 rounded-xl border-2 px-3 py-2.5 cursor-pointer ${couponId === id ? 'border-leaf-600 bg-leaf-50' : 'border-soil-200'}`}>
                      <input type="radio" name="coupon" checked={couponId === id} onChange={() => setCouponId(id)} className="w-5 h-5 accent-leaf-700" />
                      <span className={c ? 'font-semibold' : ''}>{c ? `🎁 ${t('buy.useCoupon', { code: c.code, p: c.percent })}` : t('buy.noCoupon')}</span>
                    </label>
                  )
                })}
              </div>
            ) : (
              <p className="text-sm text-soil-600">{t('buy.couponHint', { p: config.reward_percent })}</p>
            )}
          </fieldset>

          <dl className="rounded-xl bg-soil-50 p-3 space-y-1">
            <div className="flex justify-between"><dt>{t('buy.price')} × {qty}</dt><dd>{rupees(subtotal)}</dd></div>
            {coupon && <div className="flex justify-between text-leaf-800 font-semibold"><dt>{t('buy.discount')} ({coupon.percent}%)</dt><dd>−{rupees(discount)}</dd></div>}
            <div className="flex justify-between text-lg font-extrabold border-t border-soil-200 pt-1"><dt>{t('buy.total')}</dt><dd data-testid="buy-total">{rupees(subtotal - discount)}</dd></div>
          </dl>
          <p className="text-sm text-soil-600">{t('buy.cod')}</p>
          {error && <Notice kind="error">{error}</Notice>}
          <button className="btn-primary w-full" disabled={busy || stock <= 0} data-confirm="place the order">{busy && <Spinner className="h-5 w-5 text-white" />} {t('buy.place')}</button>
        </form>
      )}
    </Modal>
  )
}
