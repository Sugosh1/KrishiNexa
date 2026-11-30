// What the assistant sees: about one JPEG picture of this tab per second.
//  - Computers: real screen sharing of this tab (the browser asks for permission).
//  - Phones and browsers without screen sharing: the site draws a picture of the page itself.
// Pictures always match the visible part of the page (the viewport), so the 0-1000 positions the
// model gives can be mapped straight to the screen (see tools.js).
import { toBase64 } from './audio.js'

const MAX_SIDE = 768
const INTERVAL_MS = 1000

export const canShareScreen = () => Boolean(navigator.mediaDevices?.getDisplayMedia)
  && !window.matchMedia('(pointer: coarse)').matches

export class ScreenError extends Error {
  constructor(code, message) { super(message); this.code = code }
}

function scaled(w, h) {
  const k = Math.min(1, MAX_SIDE / Math.max(w, h))
  return [Math.round(w * k), Math.round(h * k)]
}

async function canvasToBase64(canvas) {
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.6))
  return blob ? toBase64(await blob.arrayBuffer()) : null
}

/** Shared tab, cropped to the viewport when the browser supports Region Capture. */
async function startShare() {
  let stream
  try {
    stream = await navigator.mediaDevices.getDisplayMedia({
      video: { displaySurface: 'browser', frameRate: 5 },
      audio: false,
      preferCurrentTab: true,
      selfBrowserSurface: 'include',
      surfaceSwitching: 'exclude',
    })
  } catch (e) {
    throw new ScreenError('share_denied', e?.message || 'Screen sharing was not allowed.')
  }
  const [track] = stream.getVideoTracks()
  const surface = track.getSettings().displaySurface
  if (surface && surface !== 'browser') {
    stream.getTracks().forEach((t) => t.stop())
    throw new ScreenError('wrong_surface', 'Please share this tab (not the whole screen or a window).')
  }
  // Crop to a full-viewport box: proves it is this tab and makes the picture match the viewport exactly.
  let box = null
  if (window.CropTarget && track.cropTo) {
    box = document.createElement('div')
    box.setAttribute('data-agent-ui', '')
    box.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:-1'
    document.body.appendChild(box)
    try {
      await track.cropTo(await window.CropTarget.fromElement(box))
    } catch {
      stream.getTracks().forEach((t) => t.stop())
      box.remove()
      throw new ScreenError('wrong_surface', 'Please share this tab (the KrishiNexa tab).')
    }
  }
  const video = document.createElement('video')
  video.muted = true
  video.playsInline = true
  video.srcObject = stream
  await video.play()
  const canvas = document.createElement('canvas')
  return {
    mode: 'share',
    track,
    async grab() {
      if (!video.videoWidth) return null
      const [w, h] = scaled(video.videoWidth, video.videoHeight)
      canvas.width = w
      canvas.height = h
      canvas.getContext('2d').drawImage(video, 0, 0, w, h)
      return canvasToBase64(canvas)
    },
    stop() {
      stream.getTracks().forEach((t) => t.stop())
      video.srcObject = null
      box?.remove()
    },
  }
}

/** Picture of the visible part of the page, drawn by the site itself (no permission needed). */
async function startSnapshot() {
  const { toCanvas } = await import('html-to-image') // only needed on phones: load on demand
  return {
    mode: 'snapshot',
    async grab() {
      const vw = window.innerWidth
      const vh = window.innerHeight
      const [w, h] = scaled(vw, vh)
      const canvas = await toCanvas(document.body, {
        width: vw,
        height: vh,
        canvasWidth: w,
        canvasHeight: h,
        pixelRatio: 1,
        backgroundColor: '#ffffff',
        cacheBust: false,
        skipFonts: true,
        style: { transform: `translate(${-window.scrollX}px, ${-window.scrollY}px)`, transformOrigin: 'top left' },
        filter: (node) => !(node instanceof Element && node.hasAttribute('data-agent-ui') && node.tagName !== 'BODY'),
      })
      return canvasToBase64(canvas)
    },
    stop() {},
  }
}

/** Starts sending pictures. `onFrame(base64Jpeg)`; returns { mode, captureNow(), stop() }. */
export async function startScreen({ onFrame, onEnded, preferShare = canShareScreen() }) {
  const source = preferShare ? await startShare() : await startSnapshot()
  let busy = false
  let stopped = false
  const send = async () => {
    if (busy || stopped || document.hidden) return
    busy = true
    try {
      const jpeg = await source.grab()
      if (jpeg && !stopped) onFrame(jpeg)
    } catch { /* skip this picture */ } finally { busy = false }
  }
  const timer = setInterval(send, INTERVAL_MS)
  send()
  source.track?.addEventListener('ended', () => onEnded?.())
  return {
    mode: source.mode,
    /** Send a fresh picture soon, e.g. right after an action, so the model sees the result. */
    captureNow(delay = 450) { setTimeout(send, delay) },
    stop() {
      stopped = true
      clearInterval(timer)
      source.stop()
    },
  }
}

/** One picture of the visible page (used by tests and for checking the phone mode). */
export async function snapshotOnce() {
  const source = await startSnapshot()
  return source.grab()
}
