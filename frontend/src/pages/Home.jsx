import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import LiveAuctions, { MyBidsRow } from '../components/LiveAuctions.jsx'
import { t } from '../i18n/index.js'

export default function Home() {
  const { hash } = useLocation()

  useEffect(() => {
    if (!hash) return
    const id = setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
    return () => clearTimeout(id)
  }, [hash])

  return (
    <div className="space-y-10">
      {/* 1. Sell Your Crop */}
      <section id="sell" className="scroll-mt-20">
        <div className="card p-6 sm:p-8 grid sm:grid-cols-[1fr_auto] gap-6 items-center">
          <div>
            <h2 className="section-title">{t('sell.title')}</h2>
            <p className="mt-2 text-soil-700 max-w-2xl">{t('sell.intro')}</p>
            <ol className="mt-4 grid sm:grid-cols-3 gap-3">
              {['sell.step1', 'sell.step2', 'sell.step3'].map((k, i) => (
                <li key={k} className="flex gap-3 items-start rounded-xl bg-leaf-50 p-3">
                  <span className="w-8 h-8 shrink-0 rounded-full bg-leaf-700 text-white font-bold flex items-center justify-center">{i + 1}</span>
                  <span className="text-soil-800">{t(k)}</span>
                </li>
              ))}
            </ol>
          </div>
          <div className="flex flex-col gap-2">
            <Link to="/sell" className="btn-primary text-lg">{t('sell.cta')}</Link>
            <Link to="/my-listings" className="btn-ghost">{t('user.myListings')}</Link>
          </div>
        </div>
      </section>

      {/* 2. Live auctions: only the All Crops row; crop rows are on the View All page */}
      <section id="auctions" className="scroll-mt-20">
        <LiveAuctions />
      </section>

      {/* 3. My Bids: everything I have bid on, right under All Crops */}
      <section id="my-bids" className="scroll-mt-20">
        <MyBidsRow />
      </section>
    </div>
  )
}
