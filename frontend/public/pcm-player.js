/**
 * pcm-player.js - Real-Time 24kHz Streaming Audio Player with Instant Barge-In
 * 
 * Schedules 24kHz 16-bit PCM audio chunks sequentially on the Web Audio timeline.
 * Implements instant purge on barge-in so playback stops in <5ms when interrupted.
 */

class PCMPlayer {
  constructor(sampleRate = 24000) {
    this.sampleRate = sampleRate;
    this.audioCtx = null;
    this.analyser = null;
    this.freqDataArray = null;
    this.timeDataArray = null;
    this.nextPlayTime = 0;
    this.activeSources = [];
    this.isPlaying = false;
  }

  init() {
    if (!this.audioCtx) {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      this.audioCtx = new AudioContextClass({ sampleRate: this.sampleRate });

      // Hardware Audio Analyser for 60 FPS Visual Companion Motion
      this.analyser = this.audioCtx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.8;
      this.analyser.connect(this.audioCtx.destination);

      this.freqDataArray = new Uint8Array(this.analyser.frequencyBinCount);
      this.timeDataArray = new Uint8Array(this.analyser.fftSize);
    }
    if (this.audioCtx.state === "suspended") {
      this.audioCtx.resume();
    }
  }

  /**
   * Returns current frequency magnitude spectrum (128 bins, values 0-255).
   */
  getFrequencyData() {
    if (!this.analyser || !this.isPlaying) {
      return null;
    }
    this.analyser.getByteFrequencyData(this.freqDataArray);
    return this.freqDataArray;
  }

  /**
   * Returns instantaneous RMS energy in range [0.0, 1.0].
   */
  getRMS() {
    if (!this.analyser || !this.isPlaying) {
      return 0.0;
    }
    this.analyser.getByteTimeDomainData(this.timeDataArray);
    let sum = 0;
    for (let i = 0; i < this.timeDataArray.length; i++) {
      const normalized = (this.timeDataArray[i] - 128) / 128.0;
      sum += normalized * normalized;
    }
    const rms = Math.sqrt(sum / this.timeDataArray.length);
    return Math.min(1.0, rms * 2.2); // Scaled for lively visual responsiveness
  }

  /**
   * Feed a raw ArrayBuffer containing 16-bit linear PCM at 24,000Hz.
   */
  feed(arrayBuffer) {
    this.init();

    const int16 = new Int16Array(arrayBuffer);
    if (int16.length === 0) return;

    // Convert Int16 to Float32
    const float32 = new Float32Array(int16.length);
    for (let i = 0; i < int16.length; i++) {
      float32[i] = int16[i] / 32768.0;
    }

    const audioBuffer = this.audioCtx.createBuffer(1, float32.length, this.sampleRate);
    audioBuffer.getChannelData(0).set(float32);

    const source = this.audioCtx.createBufferSource();
    source.buffer = audioBuffer;
    // Pipe through analyser for zero-latency 60 FPS motion graphics
    source.connect(this.analyser);

    // Schedule seamlessly on the audio timeline with anti-stutter jitter buffer
    const currentTime = this.audioCtx.currentTime;
    if (this.nextPlayTime < currentTime) {
      // Add a tiny 40ms lead-in cushion on speech onset / network gap to absorb jitter
      // and guarantee unbroken, continuous 24kHz voice output with zero stutter.
      this.nextPlayTime = currentTime + 0.040;
    }

    source.start(this.nextPlayTime);
    this.nextPlayTime += audioBuffer.duration;
    this.activeSources.push(source);
    this.isPlaying = true;

    source.onended = () => {
      const idx = this.activeSources.indexOf(source);
      if (idx !== -1) {
        this.activeSources.splice(idx, 1);
      }
      if (this.activeSources.length === 0) {
        this.isPlaying = false;
      }
    };
  }

  /**
   * Instant Barge-in Purge: Immediately halts all playing and queued audio.
   */
  interrupt() {
    for (const src of this.activeSources) {
      try {
        src.stop(0);
        src.disconnect();
      } catch (e) {
        // Source already ended or stopped
      }
    }
    this.activeSources = [];
    this.isPlaying = false;
    if (this.audioCtx) {
      this.nextPlayTime = this.audioCtx.currentTime;
    }
  }

  close() {
    this.interrupt();
    if (this.audioCtx) {
      this.audioCtx.close();
      this.audioCtx = null;
    }
  }
}

window.PCMPlayer = PCMPlayer;
