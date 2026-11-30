import { useEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { APP_NAME, MENU_ITEMS } from '../config.js'
import { t } from '../i18n/index.js'

/** Slide-in sidebar. Hidden until the menu button is pressed; closes on outside click, Esc, or the × button. */
export default function Sidebar({ open, onClose }) {
  const panel = useRef(null)
  const { pathname, hash } = useLocation()

  useEffect(() => { onClose() }, [pathname, hash]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    panel.current?.querySelector('a,button')?.focus()
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])


  return (
    <div className={`fixed inset-0 z-40 ${open ? '' : 'pointer-events-none'}`} aria-hidden={!open}>
      <div className={`absolute inset-0 bg-black/40 transition-opacity ${open ? 'opacity-100' : 'opacity-0'}`} onClick={onClose} />
      <nav ref={panel} aria-label={t('nav.menu')}
        className={`absolute left-0 top-0 h-full w-72 max-w-[85vw] bg-white shadow-xl transition-transform duration-300 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex items-center justify-between px-5 py-4 bg-leaf-800 text-white">
          <span className="text-xl font-bold">{APP_NAME}</span>
          <button className="text-3xl leading-none px-2" onClick={onClose} aria-label={t('common.close')} tabIndex={open ? 0 : -1}>×</button>
        </div>
        <ul className="p-3 space-y-1">
          {MENU_ITEMS.map((item) => (
            <li key={item.key}>
              <Link to={item.href} onClick={onClose} tabIndex={open ? 0 : -1}
                className="flex items-center gap-3 rounded-xl px-4 py-3.5 text-lg font-semibold text-soil-900 hover:bg-leaf-50">
                <span aria-hidden="true">{item.icon}</span> {t(item.labelKey)}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
