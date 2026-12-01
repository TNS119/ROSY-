/**
 * companion.js - High-Performance 60 FPS Living Companion Canvas Engine
 * 
 * Renders ROSY's 🩵 Light Blue Breathing Plasma Core, Layered Atmospheric Volumetric Fog,
 * and Real-Time 24kHz Voice-Reactive Acoustic Shockwaves.
 */

class CompanionRenderer {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.dpr = window.devicePixelRatio || 1;

    // Dimensions
    this.width = canvas.width;
    this.height = canvas.height;

    // State: 'idle', 'speaking', 'listening', 'standby'
    this.state = "idle";
    this.pcmPlayer = null;

    // Time & kinetic parameters
    this.startTime = performance.now();
    this.lastTime = this.startTime;
    this.isRunning = false;

    // Kinetic Breathing Constants
    this.baseRadiusRatio = 0.28; // Fraction of min(w, h)
    this.breathSpeed = 0.00175;  // ~3.6s cycle (0.28 Hz)
    this.currentScale = 1.0;
    this.targetScale = 1.0;

    // Acoustic Ripple Rings
    this.shockwaves = [];
    this.lastRingSpawn = 0;

    // Volumetric Atmospheric Fog Particles (Bed beneath the orb)
    this.fogParticles = [];
    this.initFogParticles(24);

    // Bind loop
    this.render = this.render.bind(this);
    this.resize(this.canvas.clientWidth || 140, this.canvas.clientHeight || 140);
  }

  initFogParticles(count) {
    this.fogParticles = [];
    for (let i = 0; i < count; i++) {
      this.fogParticles.push({
        x: Math.random() * 1.4 - 0.2, // Normalized x [-0.2, 1.2]
        y: 0.72 + Math.random() * 0.24, // Sits in lower 72%-96% of canvas
        radius: 18 + Math.random() * 22, // Size in px
        baseAlpha: 0.12 + Math.random() * 0.18,
        speedX: (0.00008 + Math.random() * 0.00012) * (Math.random() > 0.5 ? 1 : -1),
        phase: Math.random() * Math.PI * 2,
        phaseSpeed: 0.001 + Math.random() * 0.0015,
      });
    }
  }

  resize(cssWidth, cssHeight) {
    this.dpr = window.devicePixelRatio || 1;
    this.width = cssWidth;
    this.height = cssHeight;

    this.canvas.width = cssWidth * this.dpr;
    this.canvas.height = cssHeight * this.dpr;
    this.canvas.style.width = `${cssWidth}px`;
    this.canvas.style.height = `${cssHeight}px`;

    this.ctx.resetTransform();
    this.ctx.scale(this.dpr, this.dpr);
  }

  setAudioSource(pcmPlayer) {
    this.pcmPlayer = pcmPlayer;
  }

  setState(state) {
    if (this.state !== state) {
      this.state = state;
    }
  }

  start() {
    if (!this.isRunning) {
      this.isRunning = true;
      requestAnimationFrame(this.render);
    }
  }

  stop() {
    this.isRunning = false;
  }

  render(timestamp) {
    if (!this.isRunning) return;

    const dt = timestamp - this.lastTime;
    this.lastTime = timestamp;
    const elapsed = timestamp - this.startTime;

    const ctx = this.ctx;
    const w = this.width;
    const h = this.height;
    const cx = w * 0.5;
    const cy = h * 0.44; // Slightly elevated to give room for the mist bed below
    const baseR = Math.min(w, h) * this.baseRadiusRatio;

    // Clear canvas with full transparent alpha
    ctx.clearRect(0, 0, w, h);

    // 1. Audio Energy Analysis (RMS & Frequency)
    let rms = 0.0;
    let freqData = null;
    let isVoiceActive = false;

    if (this.pcmPlayer && this.pcmPlayer.isPlaying) {
      rms = this.pcmPlayer.getRMS();
      freqData = this.pcmPlayer.getFrequencyData();
      if (rms > 0.03) {
        isVoiceActive = true;
        if (this.state !== "standby") {
          this.state = "speaking";
        }
      } else if (this.state === "speaking") {
        this.state = "idle";
      }
    } else if (this.state === "speaking") {
      this.state = "idle";
    }

    // 2. Kinetic Scale Calculation
    let breathFactor = Math.sin(elapsed * this.breathSpeed) * 0.06;
    if (this.state === "standby") {
      breathFactor = Math.sin(elapsed * 0.0005) * 0.03; // Ultra-slow slumber pulse
    }

    let audioScale = 0.0;
    if (isVoiceActive) {
      audioScale = rms * 0.45; // Dynamic voice dilation
    }

    this.targetScale = 1.0 + breathFactor + audioScale;
    this.currentScale += (this.targetScale - this.currentScale) * 0.22;
    const currentR = baseR * this.currentScale;

    // 3. Render Layer 1: Volumetric Atmospheric Fog Bed (Below Orb)
    this.renderFogBed(ctx, w, h, cx, cy, elapsed, isVoiceActive, rms);

    // 4. Render Layer 2: Acoustic Harmonic Shockwave Rings
    this.renderAcousticRings(ctx, cx, cy, currentR, isVoiceActive, rms, timestamp);

    // 5. Render Layer 3: Celestial Sky-Cyan Aura & Corona Glow
    this.renderCelestialAura(ctx, cx, cy, currentR);

    // 6. Render Layer 4: High-Gloss Luminous Spherical Core
    this.renderSphericalCore(ctx, cx, cy, currentR, elapsed);

    requestAnimationFrame(this.render);
  }

  /**
   * Layer 1: Atmospheric Volumetric Fog Bed
   */
  renderFogBed(ctx, w, h, cx, cy, elapsed, isVoiceActive, rms) {
    ctx.save();
    ctx.globalCompositeOperation = "screen";

    for (const p of this.fogParticles) {
      // Horizontal drift with wrapping
      p.x += p.speedX * (isVoiceActive ? 1.8 : 1.0);
      if (p.x < -0.25) p.x = 1.25;
      if (p.x > 1.25) p.x = -0.25;

      const px = p.x * w;
      const verticalBob = Math.sin(elapsed * p.phaseSpeed + p.phase) * 4.0;
      const py = p.y * h + verticalBob;

      // Color palette transitions: Sky-cyan when active, twilight indigo when in standby
      let fogAlpha = p.baseAlpha;
      if (this.state === "standby") {
        fogAlpha *= 0.45;
      } else if (isVoiceActive) {
        fogAlpha = Math.min(0.48, fogAlpha + rms * 0.25);
      }

      const grad = ctx.createRadialGradient(px, py, 0, px, py, p.radius);
      if (this.state === "standby") {
        grad.addColorStop(0.0, `rgba(12, 74, 110, ${fogAlpha * 0.9})`);
        grad.addColorStop(0.4, `rgba(14, 116, 144, ${fogAlpha * 0.5})`);
        grad.addColorStop(1.0, "rgba(8, 12, 20, 0)");
      } else {
        // 🩵 Luminous Sky-Cyan / Aquamarine Mist
        grad.addColorStop(0.0, `rgba(125, 211, 252, ${fogAlpha * 0.95})`);
        grad.addColorStop(0.4, `rgba(56, 189, 248, ${fogAlpha * 0.6})`);
        grad.addColorStop(0.8, `rgba(2, 132, 199, ${fogAlpha * 0.2})`);
        grad.addColorStop(1.0, "rgba(2, 132, 199, 0)");
      }

      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.ellipse(px, py, p.radius * 1.5, p.radius * 0.75, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.restore();
  }

  /**
   * Layer 2: Real-Time Acoustic Shockwaves & Voice Ripple Rings
   */
  renderAcousticRings(ctx, cx, cy, currentR, isVoiceActive, rms, timestamp) {
    // Spawn new shockwave ring on prominent audio pulses
    if (isVoiceActive && rms > 0.08 && timestamp - this.lastRingSpawn > 180) {
      this.lastRingSpawn = timestamp;
      this.shockwaves.push({
        r: currentR * 0.95,
        maxR: currentR + 38 + rms * 28,
        alpha: 0.65,
        speed: 1.4 + rms * 1.8,
        color: rms > 0.35 ? "#E0F2FE" : "#7DD3FC",
      });
    }

    // Update and draw rings
    ctx.save();
    for (let i = this.shockwaves.length - 1; i >= 0; i--) {
      const sw = this.shockwaves[i];
      sw.r += sw.speed;
      const progress = (sw.r - currentR) / (sw.maxR - currentR);
      sw.alpha = Math.max(0, 0.65 * (1.0 - progress));

      if (sw.alpha <= 0.01 || sw.r >= sw.maxR) {
        this.shockwaves.splice(i, 1);
        continue;
      }

      ctx.strokeStyle = sw.color;
      ctx.globalAlpha = sw.alpha;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(cx, cy, sw.r, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.restore();
  }

  /**
   * Layer 3: Celestial Sky-Cyan Aura & Corona Glow
   */
  renderCelestialAura(ctx, cx, cy, currentR) {
    ctx.save();
    ctx.globalCompositeOperation = "screen";

    const auraRadius = currentR * 2.3;
    const auraGrad = ctx.createRadialGradient(cx, cy, currentR * 0.6, cx, cy, auraRadius);

    if (this.state === "standby") {
      auraGrad.addColorStop(0.0, "rgba(8, 47, 73, 0.6)");
      auraGrad.addColorStop(0.4, "rgba(12, 74, 110, 0.25)");
      auraGrad.addColorStop(1.0, "rgba(8, 12, 20, 0)");
    } else {
      // 🩵 Radiant Light Blue Corona Aura
      auraGrad.addColorStop(0.0, "rgba(125, 211, 252, 0.75)");
      auraGrad.addColorStop(0.3, "rgba(56, 189, 248, 0.45)");
      auraGrad.addColorStop(0.65, "rgba(2, 132, 199, 0.20)");
      auraGrad.addColorStop(1.0, "rgba(2, 132, 199, 0)");
    }

    ctx.fillStyle = auraGrad;
    ctx.beginPath();
    ctx.arc(cx, cy, auraRadius, 0, Math.PI * 2);
    ctx.fill();

    ctx.restore();
  }

  /**
   * Layer 4: High-Gloss Luminous Spherical Core
   */
  renderSphericalCore(ctx, cx, cy, currentR, elapsed) {
    ctx.save();

    // 1. Core Sphere Base Fill
    const coreGrad = ctx.createRadialGradient(
      cx - currentR * 0.28,
      cy - currentR * 0.28,
      currentR * 0.05,
      cx,
      cy,
      currentR
    );

    if (this.state === "standby") {
      coreGrad.addColorStop(0.0, "#38BDF8");
      coreGrad.addColorStop(0.35, "#0284C7");
      coreGrad.addColorStop(0.75, "#0F172A");
      coreGrad.addColorStop(1.0, "#080C14");
    } else {
      // 🩵 Iconic Light Blue Radiant Core (#E0F2FE -> #38BDF8 -> #0284C7)
      coreGrad.addColorStop(0.0, "#F0F9FF"); // Pure bright highlights
      coreGrad.addColorStop(0.2, "#BAE6FD"); // Sky cyan luster
      coreGrad.addColorStop(0.55, "#38BDF8"); // Vibrant light blue
      coreGrad.addColorStop(0.85, "#0284C7"); // Deep cyan mantle
      coreGrad.addColorStop(1.0, "#0369A1"); // Shadow limb
    }

    ctx.fillStyle = coreGrad;
    ctx.beginPath();
    ctx.arc(cx, cy, currentR, 0, Math.PI * 2);
    ctx.fill();

    // 2. Specular Fresnel Rim Glow & Top-Left Caustic Highlight
    const highlightGrad = ctx.createRadialGradient(
      cx - currentR * 0.32,
      cy - currentR * 0.34,
      0,
      cx - currentR * 0.32,
      cy - currentR * 0.34,
      currentR * 0.55
    );
    highlightGrad.addColorStop(0.0, "rgba(255, 255, 255, 0.85)");
    highlightGrad.addColorStop(0.4, "rgba(224, 242, 254, 0.45)");
    highlightGrad.addColorStop(1.0, "rgba(255, 255, 255, 0)");

    ctx.fillStyle = highlightGrad;
    ctx.beginPath();
    ctx.arc(cx, cy, currentR, 0, Math.PI * 2);
    ctx.fill();

    // 3. Crisp Inner Neon Stroke
    ctx.strokeStyle = this.state === "standby" ? "rgba(56, 189, 248, 0.35)" : "rgba(224, 242, 254, 0.75)";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.arc(cx, cy, currentR - 0.6, 0, Math.PI * 2);
    ctx.stroke();

    ctx.restore();
  }
}

window.CompanionRenderer = CompanionRenderer;
