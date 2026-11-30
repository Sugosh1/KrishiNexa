import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { t } from '../i18n/index.js'
import { Player, startMic } from '../voice/audio.js'
import { ScreenError, snapshotOnce, startScreen } from '../voice/screen.js'
import { createToolRunner } from '../voice/tools.js'

// The Gemini library is big: load it only when needed (and quietly in the background once the page is idle).
const loadGenAI = () => import('@google/genai')

const STATUS_STYLE = {
  starting: 'bg-soil-500', listening: 'bg-leaf-600', speaking: 'bg-harvest-500', working: 'bg-harvest-600', error: 'bg-red-600',
}

/**
 * Voice assistant (Gemini Live). The farmer speaks; Gemini hears them, sees this tab about once a second
 * (screen share on computers, page pictures on phones) and uses the website through the actions in
 * voice/tools.js. Important actions (bid, order, listing, choosing a buyer, ...) need a spoken "yes".
 * The connection goes straight from the browser to Google with a single-use token from our server.
 */
export default function VoiceAgent() {
  const navigate = useNavigate()
  const [state, setState] = useState('off') // off | starting | listening | speaking | working | error
  const [error, setError] = useState(null)
  const [captions, setCaptions] = useState([])
  const [mode, setMode] = useState(null)
  const parts = useRef({})
  const navRef = useRef(navigate)
  navRef.current = navigate

  const addCaption = useCallback((who, text, finished) => {
    if (!text) return
    setCaptions((list) => {
      const last = list[list.length - 1]
      if (last && last.who === who && !last.done) return [...list.slice(0, -1), { who, text: last.text + text, done: finished }]
      return [...list.slice(-5), { who, text, done: finished }]
    })
  }, [])

  const stop = useCallback((message) => {
    const p = parts.current
    parts.current = {}
    p.closing = true
    try { p.session?.close() } catch { /* already closed */ }
    p.mic?.stop()
    p.screen?.stop()
    p.player?.close()
    setMode(null)
    if (message) { setError(message); setState('error') } else setState('off')
  }, [])

  useEffect(() => () => stop(), [stop])
  useEffect(() => {
    const id = setTimeout(() => { loadGenAI().catch(() => {}) }, 4000)
    return () => clearTimeout(id)
  }, [])
  // Test/debug hook: run the assistant's actions without Gemini (used by the browser tests).
  useEffect(() => {
    window.knVoice = { tools: createToolRunner({ navigate: (to) => navRef.current(to), onStop: () => stop() }), snapshot: snapshotOnce }
    return () => { delete window.knVoice }
  }, [stop])

  const start = useCallback(async () => {
    if (parts.current.session || state === 'starting') return
    setError(null)
    setCaptions([])
    setState('starting')
    const p = { player: new Player() }
    parts.current = p
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) throw new Error(t('voice.noMic'))
      const ready = await api('/api/voice/status')
      if (!ready.enabled) throw new Error(t('voice.notSetUp'))

      // 1. What the assistant sees. Screen sharing must be asked for right after the tap, so it comes first.
      try {
        p.screen = await startScreen({
          onFrame: (jpeg) => p.session?.sendRealtimeInput({ video: { data: jpeg, mimeType: 'image/jpeg' } }),
          onEnded: () => stop(t('voice.shareEnded')),
        })
      } catch (e) {
        if (e instanceof ScreenError) throw new Error(e.code === 'wrong_surface' ? t('voice.wrongSurface') : t('voice.shareDenied'))
        throw e
      }
      setMode(p.screen.mode)
      const { token, model } = await api('/api/voice/token', { method: 'POST' })

      // 2. Connect to Gemini Live with the single-use token (settings are locked on our server).
      const runner = createToolRunner({ navigate: (to) => navRef.current(to), onStop: () => stop() })
      const { GoogleGenAI, Modality } = await loadGenAI()
      const ai = new GoogleGenAI({ apiKey: token, httpOptions: { apiVersion: 'v1alpha' } })
      p.session = await ai.live.connect({
        model,
        config: { responseModalities: [Modality.AUDIO] },
        callbacks: {
          onmessage: async (msg) => {
            const content = msg.serverContent
            if (content?.interrupted) p.player.stop()
            for (const part of content?.modelTurn?.parts || []) {
              if (part.inlineData?.data && part.inlineData.mimeType?.startsWith('audio/')) {
                const rate = Number(/rate=(\d+)/.exec(part.inlineData.mimeType)?.[1]) || 24000
                p.player.play(part.inlineData.data, rate)
                setState('speaking')
              }
            }
            if (content?.inputTranscription?.text) addCaption('you', content.inputTranscription.text, content.inputTranscription.finished)
            if (content?.outputTranscription?.text) addCaption('agent', content.outputTranscription.text, content.outputTranscription.finished)
            if (content?.turnComplete) setState('listening')
            const calls = msg.toolCall?.functionCalls || []
            if (calls.length) {
              setState('working')
              const responses = []
              for (const call of calls) {
                const result = await runner.run(call.name, call.args)
                responses.push({ id: call.id, name: call.name, response: result })
              }
              p.session?.sendToolResponse({ functionResponses: responses })
              p.screen?.captureNow()
              setState('listening')
            }
            if (msg.goAway) addCaption('agent', ` ${t('voice.endingSoon')}`, true)
          },
          onerror: () => { if (!p.closing) stop(t('voice.connectionLost')) },
          onclose: (e) => { if (!p.closing) stop(e?.reason ? `${t('voice.closed')} (${e.reason})` : t('voice.closed')) },
        },
      })

      // 3. Microphone on. Then ask the assistant to greet the farmer.
      p.mic = await startMic((pcm) => p.session?.sendRealtimeInput({ audio: { data: pcm, mimeType: 'audio/pcm;rate=16000' } }))
      p.session.sendClientContent({
        turns: [{ role: 'user', parts: [{ text: `(The voice assistant was just switched on. The browser language is ${navigator.language}. Greet the user in one short sentence and ask what they want to do.)` }] }],
        turnComplete: true,
      })
      setState('listening')
    } catch (e) {
      const message = e?.name === 'NotAllowedError' ? t('voice.micDenied') : (e?.message || t('voice.failed'))
      stop(message)
    }
  }, [addCaption, state, stop])

  const active = state !== 'off' && state !== 'error'
  const label = active ? t(`voice.state.${state}`) : t('voice.speak')

  return (
    <div data-agent-ui="" className="fixed bottom-4 right-4 z-[60] flex flex-col items-end gap-2 max-w-[calc(100vw-2rem)]">
      {(active || error) && (
        <div className="w-80 max-w-full rounded-2xl bg-white shadow-xl border border-soil-100 overflow-hidden" role="region" aria-label={t('voice.title')}>
          <div className="flex items-center justify-between gap-2 px-4 py-2.5 bg-leaf-800 text-white">
            <span className="flex items-center gap-2 font-semibold">
              <span className={`inline-block w-2.5 h-2.5 rounded-full ${STATUS_STYLE[state] || 'bg-soil-400'} ${state === 'listening' ? 'animate-pulse' : ''}`} aria-hidden="true" />
              {error ? t('voice.title') : label}
            </span>
            {active && <button className="rounded-lg bg-white/15 px-3 py-1 text-sm font-semibold hover:bg-white/25" onClick={() => stop()}>{t('voice.stop')}</button>}
            {error && <button className="text-2xl leading-none px-1" onClick={() => { setError(null); setState('off') }} aria-label={t('common.close')}>×</button>}
          </div>
          <div className="px-4 py-3 space-y-1.5 max-h-[35vh] overflow-y-auto text-sm" aria-live="polite">
            {error ? <p className="text-red-800 font-medium" role="alert">{error}</p>
              : !captions.length ? <p className="text-soil-600">{state === 'starting' ? t('voice.connecting') : t('voice.hint')}</p>
              : captions.map((c, i) => (
                <p key={i} className={c.who === 'you' ? 'text-soil-900' : 'text-leaf-800'}>
                  <b>{c.who === 'you' ? t('voice.you') : t('voice.assistant')}:</b> {c.text}
                </p>
              ))}
          </div>
          {active && (
            <p className="px-4 pb-2.5 text-[11px] leading-snug text-soil-500">
              {mode === 'snapshot' ? t('voice.privacySnapshot') : t('voice.privacyShare')}
            </p>
          )}
        </div>
      )}
      <button onClick={active ? () => stop() : start} aria-pressed={active}
        aria-label={active ? t('voice.stop') : t('voice.speak')}
        className={`flex items-center gap-2 rounded-full pl-4 pr-5 h-14 shadow-xl font-bold text-white transition ${active ? 'bg-red-600 hover:bg-red-700' : 'bg-leaf-700 hover:bg-leaf-800'}`}>
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          {active ? <rect x="6" y="6" width="12" height="12" rx="2" /> : <><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></>}
        </svg>
        <span>{active ? t('voice.stop') : t('voice.speak')}</span>
      </button>
    </div>
  )
}
