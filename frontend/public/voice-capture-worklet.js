// Microphone -> 16-bit PCM chunks (about 100 ms each) for the Gemini Live API.
// Runs in an AudioContext created at 16 kHz, so no resampling is needed here.
class CaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super()
    this.buffer = new Int16Array(1600)
    this.length = 0
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0]
    if (channel) {
      for (let i = 0; i < channel.length; i++) {
        const s = Math.max(-1, Math.min(1, channel[i]))
        this.buffer[this.length++] = s < 0 ? s * 0x8000 : s * 0x7fff
        if (this.length === this.buffer.length) {
          this.port.postMessage(this.buffer.buffer.slice(0))
          this.length = 0
        }
      }
    }
    return true
  }
}

registerProcessor('kn-capture', CaptureProcessor)
