/**
 * pcm-processor.js - AudioWorklet for Real-Time Microphone Ingress
 * 
 * Runs on a dedicated audio thread off the main JavaScript UI thread.
 * Downsamples input microphone audio (typically 44.1kHz or 48kHz) to 16,000Hz 
 * 16-bit linear mono PCM required by the Gemini Live API.
 */

class PCMProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.targetSampleRate = 16000;
    this.buffer = [];
    this.chunkSize = 1024; // Low-latency 64ms streaming chunks (sub-100ms conversational responsiveness)
  }

  process(inputs, outputs, parameters) {
    const input = inputs[0];
    if (!input || input.length === 0) return true;

    const channelData = input[0]; // Mono channel
    const currentSampleRate = sampleRate; // Global AudioWorklet sampleRate

    // Downsample to 16kHz
    const sampleRateRatio = currentSampleRate / this.targetSampleRate;
    const newSampleCount = Math.floor(channelData.length / sampleRateRatio);

    for (let i = 0; i < newSampleCount; i++) {
      const sourceIndex = Math.floor(i * sampleRateRatio);
      const sample = channelData[sourceIndex];

      // Convert Float32 (-1.0 to 1.0) to 16-bit signed integer (-32768 to 32767)
      const clamped = Math.max(-1, Math.min(1, sample));
      const int16 = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
      this.buffer.push(Math.round(int16));

      // Emit chunk once accumulated
      if (this.buffer.length >= this.chunkSize) {
        const int16Array = new Int16Array(this.buffer);
        this.port.postMessage(int16Array.buffer, [int16Array.buffer]);
        this.buffer = [];
      }
    }

    return true;
  }
}

registerProcessor("pcm-processor", PCMProcessor);
