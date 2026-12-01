import { useEffect, useRef, useState } from 'react'
import { getLanguage, LANGUAGE_NAMES, setLanguage, t } from '../i18n/index.js'

/** 🌐 Translate: switches the whole site between English, Kannada and Hindi instantly. */
export default function LanguageButton() {
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  const lang = getLanguage()

  useEffect(() => {
    if (!open) return
    const onDown = (e) => box.current && !box.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open])

  return (
    <div className="relative" ref={box}>
      <button className="flex items-center gap-1 rounded-xl px-2.5 py-2 font-semibold whitespace-nowrap hover:bg-leaf-700"
        onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="menu" aria-label={t('lang.button')} title={t('lang.button')}>
        <span aria-hidden="true">🌐</span>
        <span className="hidden sm:inline">{LANGUAGE_NAMES[lang]}</span>
        <span className="sm:hidden text-sm uppercase">{lang}</span>
      </button>
      {open && (
        <div role="menu" className="absolute right-0 mt-2 w-44 bg-white text-soil-900 rounded-2xl shadow-xl border border-soil-100 overflow-hidden z-50">
          <p className="px-4 pt-3 pb-1 text-xs font-semibold uppercase text-soil-500">{t('lang.button')}</p>
          {Object.entries(LANGUAGE_NAMES).map(([code, name]) => (
            <button key={code} role="menuitemradio" aria-checked={code === lang} lang={code}
              className={`w-full text-left px-4 py-3 font-medium hover:bg-leaf-50 flex justify-between ${code === lang ? 'text-leaf-800 font-bold' : ''}`}
              onClick={() => { setLanguage(code); setOpen(false) }}>
              {name} {code === lang && <span aria-hidden="true">✓</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
