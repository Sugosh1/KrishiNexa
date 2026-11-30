// Voice in and out for the Gemini Live API: microphone as 16 kHz PCM, replies played from 24 kHz PCM.

export function toBase64(buffer) {
  const bytes = new Uint8Array(buffer)
  let s = ''
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000))
  return btoa(s)
}

function fromBase64(b64) {
  const s = atob(b64)
  const bytes = new Uint8Array(s.length)
  for (let i = 0; i < s.length; i++) bytes[i] = s.charCodeAt(i)
  return bytes.buffer
}

/** Starts the microphone. `onChunk(base64Pcm)` gets ~100 ms of 16 kHz mono audio at a time. */
export async function startMic(onChunk) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  })
  const ctx = new AudioContext({ sampleRate: 16000 })
  await ctx.audioWorklet.addModule('/voice-capture-worklet.js')
  const source = ctx.createMediaStreamSource(stream)
  const node = new AudioWorkletNode(ctx, 'kn-capture')
  node.port.onmessage = (e) => onChunk(toBase64(e.data))
  source.connect(node)
  return {
    stop() {
      node.port.onmessage = null
      source.disconnect()
      node.disconnect()
      stream.getTracks().forEach((t) => t.stop())
      ctx.close().catch(() => {})
    },
  }
}

/** Plays the assistant's voice. Chunks are queued back to back; stop() cuts it off (user interrupted). */
export class Player {
  constructor() {
    this.ctx = new AudioContext({ sampleRate: 24000 })
    this.nextTime = 0
    this.sources = new Set()
  }

  get speaking() { return this.sources.size > 0 }

  play(base64Pcm, rate = 24000) {
    if (this.ctx.state === 'suspended') this.ctx.resume()
    const pcm = new Int16Array(fromBase64(base64Pcm))
    if (!pcm.length) return
    const buf = this.ctx.createBuffer(1, pcm.length, rate)
    const data = buf.getChannelData(0)
    for (let i = 0; i < pcm.length; i++) data[i] = pcm[i] / 0x8000
    const src = this.ctx.createBufferSource()
    src.buffer = buf
    src.connect(this.ctx.destination)
    const start = Math.max(this.ctx.currentTime + 0.02, this.nextTime)
    src.start(start)
    this.nextTime = start + buf.duration
    this.sources.add(src)
    src.onended = () => this.sources.delete(src)
  }

  stop() {
    this.sources.forEach((s) => { try { s.stop() } catch { /* already stopped */ } })
    this.sources.clear()
    this.nextTime = 0
  }

  close() {
    this.stop()
    this.ctx.close().catch(() => {})
  }
}
