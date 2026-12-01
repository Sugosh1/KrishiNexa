// The assistant's hands: carries out the actions Gemini asks for (see backend/app/services/voice.py).
// Positions come on a 0-1000 scale of the picture Gemini saw, which always shows the viewport.
// A model's guess can be off by a few pixels, so every click "snaps" to the nearest real button, link
// or field, preferring the one whose text matches what the model said it is clicking.
// Buttons marked data-confirm="..." are important: they only run with user_confirmed = true.

export const PAGE_ROUTES = {
  home: '/', all_auctions: '/auctions', sell: '/sell', crop_prices: '/prices', agrimart: '/shop',
  rewards: '/rewards', my_listings: '/my-listings', my_bids: '/my-bids', my_orders: '/my-orders',
  chats: '/chats', admin: '/admin', wallet: '/wallet', payments: '/payments',
}

const CLICKABLE = 'a[href],button,input,select,textarea,summary,label,[role=button],[role=tab],[role=link],[role=checkbox],[role=radio],[role=option],[tabindex]:not([tabindex="-1"])'
const FIELD = 'input:not([type=hidden]):not([type=button]):not([type=submit]):not([type=checkbox]):not([type=radio]),textarea,select'
const FILLER = new Set(['the', 'a', 'an', 'button', 'link', 'field', 'box', 'tab', 'card', 'icon', 'option', 'dropdown', 'input', 'text', 'menu', 'on', 'of', 'to'])
const SNAP_PX = 110

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const isAgentUi = (el) => Boolean(el.closest('[data-agent-ui]'))
const words = (s) => (s || '').toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter((w) => w && !FILLER.has(w))

function visible(el) {
  const r = el.getBoundingClientRect()
  if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.right < 0 || r.top > innerHeight || r.left > innerWidth) return false
  const st = getComputedStyle(el)
  return st.visibility !== 'hidden' && st.display !== 'none' && Number(st.opacity) > 0.05
}

/** Every bit of text a person would use to name this element. */
export function nameOf(el) {
  const parts = [el.getAttribute('aria-label'), el.getAttribute('title'), el.getAttribute('placeholder'), el.getAttribute('alt')]
  if (el.labels) parts.push(...[...el.labels].map((l) => l.innerText))
  if (el.tagName === 'SELECT') parts.push(el.selectedOptions?.[0]?.text)
  else if (el.tagName === 'INPUT' && ['submit', 'button'].includes(el.type)) parts.push(el.value)
  parts.push(el.innerText)
  el.querySelectorAll?.('img[alt]').forEach((img) => parts.push(img.alt))
  return parts.filter(Boolean).join(' ').replace(/\s+/g, ' ').trim().slice(0, 140)
}

// Words people use for icon buttons, mapped to the names our buttons have.
const ALIASES = { plus: 'more', increase: 'more', add: 'more', minus: 'less', decrease: 'less', reduce: 'less', x: 'close', cross: 'close', hamburger: 'menu', bell: 'notifications', mic: 'speak' }

const same = (a, b) => a === b || (a.length >= 3 && b.length >= 3 && (a.startsWith(b) || b.startsWith(a)))

function score(el, target) {
  const want = words(target).map((w) => ALIASES[w] || w)
  if (!want.length) return 0
  const have = words(nameOf(el))
  return want.filter((w) => have.some((h) => same(w, h))).length / want.length
}

function distance(el, x, y) {
  const r = el.getBoundingClientRect()
  const dx = Math.max(r.left - x, 0, x - r.right)
  const dy = Math.max(r.top - y, 0, y - r.bottom)
  return Math.hypot(dx, dy)
}

const toControl = (el) => (el.tagName === 'LABEL' && el.control ? el.control : el)

function candidates(selector) {
  return [...document.querySelectorAll(selector)].map(toControl).filter((el, i, a) => a.indexOf(el) === i && !isAgentUi(el) && visible(el))
}

/** Screen point (0-1000 picture scale) -> the element the model meant. */
export function findTarget({ x, y, target }, kind = 'click') {
  const px = Math.max(0, Math.min(innerWidth - 1, (Number(x) / 1000) * innerWidth))
  const py = Math.max(0, Math.min(innerHeight - 1, (Number(y) / 1000) * innerHeight))
  const selector = kind === 'field' ? FIELD : CLICKABLE
  const list = candidates(selector)
  const hit = document.elementFromPoint(px, py)
  let under = hit && !isAgentUi(hit) ? (hit.closest(selector) || hit.closest('label')?.control || null) : null
  if (under) under = toControl(under)
  if (under && kind === 'field' && !under.matches(FIELD)) under = null

  const hasWords = words(target).length > 0
  if (under && (!hasWords || score(under, target) >= 0.5)) return { el: under, px, py }
  const near = list.map((el) => ({ el, d: distance(el, px, py), s: score(el, target) }))
  const named = near.filter((c) => c.s >= 0.5 && c.d <= SNAP_PX).sort((a, b) => b.s - a.s || a.d - b.d)
  if (named.length) return { el: named[0].el, px, py }
  const exact = near.filter((c) => c.s === 1).sort((a, b) => a.d - b.d)
  if (exact.length && (!under || exact[0].d <= 300)) return { el: exact[0].el, px, py }
  if (under) return { el: under, px, py }
  if (exact.length) return { el: exact[0].el, px, py }
  const closest = near.filter((c) => c.d <= 40).sort((a, b) => a.d - b.d)
  if (closest.length) return { el: closest[0].el, px, py }
  return { el: null, px, py }
}

// ---------------------------------------------------------------- showing what the assistant does

function highlight(el, px, py) {
  const layer = document.createElement('div')
  layer.setAttribute('data-agent-ui', '')
  layer.setAttribute('aria-hidden', 'true')
  layer.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483646'
  const ring = document.createElement('div')
  ring.style.cssText = `position:absolute;left:${px - 18}px;top:${py - 18}px;width:36px;height:36px;border-radius:50%;border:4px solid #e9a21b;box-shadow:0 0 0 4px rgba(233,162,27,.35);transition:transform .5s,opacity .5s`
  layer.appendChild(ring)
  if (el) {
    const r = el.getBoundingClientRect()
    const box = document.createElement('div')
    box.style.cssText = `position:absolute;left:${r.left - 4}px;top:${r.top - 4}px;width:${r.width + 8}px;height:${r.height + 8}px;border:3px solid #2f5e22;border-radius:12px;background:rgba(74,148,51,.12);transition:opacity .5s`
    layer.appendChild(box)
  }
  document.body.appendChild(layer)
  requestAnimationFrame(() => { ring.style.transform = 'scale(1.4)' })
  setTimeout(() => { layer.style.transition = 'opacity .5s'; layer.style.opacity = '0' }, 1100)
  setTimeout(() => layer.remove(), 1700)
}

// ---------------------------------------------------------------- important actions

function importantAction(el) {
  const marked = el?.closest?.('[data-confirm]')
  return marked ? marked.getAttribute('data-confirm') : null
}

function submitButtonOf(form) {
  return form?.querySelector('button[type=submit],button:not([type]),input[type=submit]') || null
}

function needsConfirmation(el, what) {
  return {
    status: 'needs_confirmation',
    message: `"${nameOf(el) || what}" will ${what}. Read the details on the screen to the user and ask "Shall I go ahead?". `
      + 'Only if they say yes, call the same action again with user_confirmed true.',
  }
}

// ---------------------------------------------------------------- typing into React-controlled fields

function setNativeValue(el, value) {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
    : el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value)
  el.dispatchEvent(new Event('input', { bubbles: true }))
  el.dispatchEvent(new Event('change', { bubbles: true }))
}

function pad(n) { return String(n).padStart(2, '0') }

function normaliseValue(el, text) {
  const t = String(text ?? '').trim()
  if (el.type === 'number') {
    const m = t.replace(/,/g, '').match(/-?\d+(\.\d+)?/)
    return m ? m[0] : null
  }
  if (el.type === 'datetime-local') {
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(t)) return t
    const d = new Date(t)
    return Number.isNaN(d.getTime()) ? null : `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
  }
  if (el.type === 'tel') return t.replace(/\D/g, '')
  return t
}

async function typeInto(el, value) {
  el.focus({ preventScroll: true })
  if (el.type === 'number' || el.type === 'datetime-local' || el.type === 'date' || value.length > 60) {
    setNativeValue(el, value)
    return
  }
  // Letter by letter (fast) so the farmer can see what is being typed.
  const step = Math.max(1, Math.ceil(value.length / 30))
  for (let i = step; i < value.length + step; i += step) {
    setNativeValue(el, value.slice(0, i))
    await sleep(25)
  }
}

function chooseOption(select, text) {
  const want = String(text || '').trim().toLowerCase()
  const options = [...select.options].filter((o) => !o.disabled)
  const pick = options.find((o) => o.text.trim().toLowerCase() === want || o.value.toLowerCase() === want)
    || options.find((o) => o.text.toLowerCase().includes(want) && want)
    || options.find((o) => want.includes(o.text.trim().toLowerCase()) && o.text.trim())
  if (!pick) return null
  setNativeValue(select, pick.value)
  return pick.text.trim()
}

// ---------------------------------------------------------------- the actions

const offPicture = ({ x, y }) => !(Number.isFinite(Number(x)) && Number.isFinite(Number(y)) && x >= 0 && x <= 1000 && y >= 0 && y <= 1000)
const OFF_PICTURE = { status: 'error', message: 'x and y must be between 0 and 1000 on the latest picture. If the button is not visible, scroll first.' }

export function createToolRunner({ navigate, onStop }) {
  const page = () => ({ page: location.pathname + location.search })

  async function click(args) {
    if (offPicture(args)) return OFF_PICTURE
    const { el, px, py } = findTarget(args, 'click')
    highlight(el, px, py)
    if (!el) return { status: 'error', message: 'Nothing to click there. Look at the latest picture and try again.' }
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return { status: 'error', message: `"${nameOf(el)}" is greyed out and cannot be pressed right now.`, ...page() }
    if (el.tagName === 'SELECT') return { status: 'error', message: `"${nameOf(el)}" is a dropdown: use type_text with the option to choose.` }
    if (el.type === 'file') return { status: 'error', message: 'This opens a photo picker. Ask the user to tap it and choose a photo themselves.' }
    const what = importantAction(el)
    if (what && !args.user_confirmed) return needsConfirmation(el, what)
    const name = nameOf(el)
    el.focus({ preventScroll: true })
    el.click()
    await sleep(400)
    return { status: 'ok', clicked: name, ...page() }
  }

  async function typeText(args) {
    if (offPicture(args)) return OFF_PICTURE
    const { el, px, py } = findTarget(args, 'field')
    highlight(el, px, py)
    if (!el) return { status: 'error', message: 'No text box or dropdown there. Look at the latest picture and try again.' }
    if (el.disabled || el.readOnly) return { status: 'error', message: `"${nameOf(el)}" cannot be changed right now.` }
    if (el.type === 'file') return { status: 'error', message: 'This is a photo picker. Ask the user to tap it and choose a photo themselves.' }
    const label = nameOf(el)
    if (el.tagName === 'SELECT') {
      const chosen = chooseOption(el, args.text)
      if (!chosen) return { status: 'error', message: `No option "${args.text}" in "${label}". Options: ${[...el.options].map((o) => o.text.trim()).filter(Boolean).slice(0, 30).join(', ')}` }
      await sleep(250)
      return { status: 'ok', field: label, chosen, ...page() }
    }
    const value = normaliseValue(el, args.text)
    if (value === null) return { status: 'error', message: `"${args.text}" does not fit "${label}". ${el.type === 'datetime-local' ? 'Use YYYY-MM-DDTHH:MM.' : 'Use a number.'}` }
    if (args.press_enter) {
      const what = importantAction(submitButtonOf(el.form))
      if (what && !args.user_confirmed) return needsConfirmation(submitButtonOf(el.form), what)
    }
    await typeInto(el, value)
    if (args.press_enter) pressEnter(el)
    await sleep(300)
    return { status: 'ok', field: label, typed: el.value, ...page() }
  }

  function pressEnter(el) {
    el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', bubbles: true }))
    if (el.form) el.form.requestSubmit()
  }

  async function scroll({ direction }) {
    const dialog = [...document.querySelectorAll('[role=dialog]')].find((d) => d.scrollHeight > d.clientHeight && !isAgentUi(d))
    const box = dialog || document.scrollingElement
    const by = (dialog ? dialog.clientHeight : innerHeight) * 0.75
    const top = { down: box.scrollTop + by, up: box.scrollTop - by, top: 0, bottom: box.scrollHeight }[direction]
    if (top === undefined) return { status: 'error', message: 'direction must be up, down, top or bottom' }
    box.scrollTo({ top, behavior: 'smooth' })
    await sleep(500)
    const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 4
    return { status: 'ok', at_bottom: atEnd, at_top: box.scrollTop <= 2, ...page() }
  }

  async function goToPage({ page: name }) {
    const route = PAGE_ROUTES[name]
    if (!route) return { status: 'error', message: `Unknown page. Pages: ${Object.keys(PAGE_ROUTES).join(', ')}` }
    navigate(route)
    await sleep(600)
    return { status: 'ok', ...page() }
  }

  async function goBack() {
    navigate(-1)
    await sleep(600)
    return { status: 'ok', ...page() }
  }

  async function pressKey({ key, user_confirmed: confirmed }) {
    const el = document.activeElement && document.activeElement !== document.body ? document.activeElement : null
    if (key === 'Escape') {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }))
      await sleep(300)
      return { status: 'ok', ...page() }
    }
    if (key === 'Tab') {
      const list = candidates(CLICKABLE)
      const next = list[(list.indexOf(el) + 1) % list.length]
      next?.focus()
      return { status: 'ok', focused: next ? nameOf(next) : null }
    }
    if (key === 'Enter') {
      if (!el) return { status: 'error', message: 'Nothing is selected. Click a field or button first.' }
      const target = el.matches('button,a,[role=button]') ? el : submitButtonOf(el.form)
      const what = importantAction(target)
      if (what && !confirmed) return needsConfirmation(target, what)
      if (el.matches('button,a,[role=button]')) el.click()
      else pressEnter(el)
      await sleep(400)
      return { status: 'ok', ...page() }
    }
    return { status: 'error', message: 'key must be Escape, Tab or Enter' }
  }

  const tools = {
    click, type_text: typeText, scroll, go_to_page: goToPage, go_back: goBack, press_key: pressKey,
    stop_assistant: async () => { setTimeout(() => onStop?.(), 1500); return { status: 'ok' } },
  }

  return {
    names: Object.keys(tools),
    async run(name, args = {}) {
      const fn = tools[name]
      if (!fn) return { status: 'error', message: `Unknown action ${name}` }
      try {
        return await fn(args || {})
      } catch (e) {
        return { status: 'error', message: e?.message || 'The action failed.' }
      }
    },
  }
}
