/**
 * ROSY Frontend Client Controller - Phase 2 (Audio + Vision)
 * Manages AudioWorklet microphone capture (16kHz), 24kHz PCM playback, 
 * Camera & Screen Share frame ingestion (JPEG downsampling), and WebSocket messaging.
 */

let ws = null;
let audioContext = null;
let micStream = null;
let workletNode = null;
let pcmPlayer = null;
let analyser = null;
let animFrameId = null;

// Vision State
let videoStream = null;
let isVideoActive = false;
let currentVideoSource = "camera"; // "camera" | "screen"
let visionStreamInterval = null;
let framesSentCount = 0;

let isConnected = false;
let turnCount = 0;

// UI Elements - Audio & General
const toggleBtn = document.getElementById("toggleBtn");
const btnText = document.getElementById("btnText");
const btnIcon = document.getElementById("btnIcon");
const connectionStatus = document.getElementById("connectionStatus");
const transcriptFeed = document.getElementById("transcriptFeed");
const actionFeed = document.getElementById("actionFeed");
const messageCount = document.getElementById("messageCount");
const orbCore = document.getElementById("orbCore");
const waveformCanvas = document.getElementById("waveformCanvas");
const canvasCtx = waveformCanvas.getContext("2d");

// UI Elements - Dual-Section Sliding Perception Deck
const tabComputerUse = document.getElementById("tabComputerUse");
const tabVisualEffects = document.getElementById("tabVisualEffects");
const deckTabPill = document.getElementById("deckTabPill");
const computerUseSection = document.getElementById("computerUseSection");
const visualStreamSection = document.getElementById("visualStreamSection");
const browserPreview = document.getElementById("browserPreview");
const browserPlaceholder = document.getElementById("browserPlaceholder");
const computerActiveBadge = document.getElementById("computerActiveBadge");
const computerModeLabel = document.getElementById("computerModeLabel");
const activeAppStatus = document.getElementById("activeAppStatus");

// Function to smoothly switch between Computer Use & Visual Stream decks
function switchDeckTab(tab) {
  if (tab === "computer") {
    if (deckTabPill) deckTabPill.style.left = "4px";
    if (tabComputerUse) {
      tabComputerUse.classList.add("text-white");
      tabComputerUse.classList.remove("text-slate-400");
    }
    if (tabVisualEffects) {
      tabVisualEffects.classList.remove("text-white");
      tabVisualEffects.classList.add("text-slate-400");
    }
    if (computerUseSection) computerUseSection.classList.remove("hidden");
    if (visualStreamSection) visualStreamSection.classList.add("hidden");
  } else {
    if (deckTabPill) deckTabPill.style.left = "calc(50% + 0px)";
    if (tabVisualEffects) {
      tabVisualEffects.classList.add("text-white");
      tabVisualEffects.classList.remove("text-slate-400");
    }
    if (tabComputerUse) {
      tabComputerUse.classList.remove("text-white");
      tabComputerUse.classList.add("text-slate-400");
    }
    if (computerUseSection) computerUseSection.classList.add("hidden");
    if (visualStreamSection) visualStreamSection.classList.remove("hidden");
  }
}

if (tabComputerUse) {
  tabComputerUse.addEventListener("click", () => switchDeckTab("computer"));
}
if (tabVisualEffects) {
  tabVisualEffects.addEventListener("click", () => switchDeckTab("visual"));
}

// UI Elements - Vision Perception Deck
const videoPreview = document.getElementById("videoPreview");
const videoPlaceholder = document.getElementById("videoPlaceholder");
const toggleCameraBtn = document.getElementById("toggleCameraBtn");
const cameraBtnText = document.getElementById("cameraBtnText");
const toggleScreenBtn = document.getElementById("toggleScreenBtn");
const screenBtnText = document.getElementById("screenBtnText");
const inspectFrameBtn = document.getElementById("inspectFrameBtn");
const visionModeSelect = document.getElementById("visionModeSelect");
const visionStatus = document.getElementById("visionStatus");
const visionActiveBadge = document.getElementById("visionActiveBadge");
const visionModeLabel = document.getElementById("visionModeLabel");
const frameCounter = document.getElementById("frameCounter");
const shutterFlash = document.getElementById("shutterFlash");
const visionCanvas = document.getElementById("visionCanvas");
const visionCtx = visionCanvas.getContext("2d");

// UI Elements - Security Permission Modal
const permissionModal = document.getElementById("permissionModal");
const permActionName = document.getElementById("permActionName");
const permCountdown = document.getElementById("permCountdown");
const permDescription = document.getElementById("permDescription");
const permDetails = document.getElementById("permDetails");
const btnApprovePerm = document.getElementById("btnApprovePerm");
const btnDenyPerm = document.getElementById("btnDenyPerm");

let activePermissionRequestId = null;
let permissionCountdownTimer = null;

// Initialize Player & Living Companion Renderer
pcmPlayer = new PCMPlayer(24000);

let companionRenderer = null;
const companionCanvasEl = document.getElementById("companionCanvas");
if (companionCanvasEl && window.CompanionRenderer) {
  companionRenderer = new CompanionRenderer(companionCanvasEl);
  companionRenderer.setAudioSource(pcmPlayer);
  companionRenderer.start();
}

// Mouse Position Tracking for In-Browser Screen Cursor Overlay
let clientMousePos = { x: -1, y: -1, visible: false };
window.addEventListener("mousemove", (e) => {
  clientMousePos.x = e.clientX;
  clientMousePos.y = e.clientY;
  clientMousePos.visible = true;
});
window.addEventListener("mouseleave", () => {
  clientMousePos.visible = false;
});

// Visualizer Animation Loop & Voice-Triggered Auto Snapshot
let lastSpeechSnapTime = 0;
let lastWaveformDraw = 0;

function drawWaveform(now) {
  animFrameId = requestAnimationFrame(drawWaveform);

  // CPU Saver: Stop visualizer when window is hidden
  if (document.hidden) return;
  const nowMs = now || performance.now();
  if (!analyser || !isConnected) {
    if (nowMs - lastWaveformDraw < 250) return; // 4 FPS idle
  } else {
    if (nowMs - lastWaveformDraw < 40) return; // 25 FPS active
  }
  lastWaveformDraw = nowMs;

  if (!analyser) {
    canvasCtx.fillStyle = "rgba(11, 18, 34, 0.4)";
    canvasCtx.fillRect(0, 0, waveformCanvas.width, waveformCanvas.height);
    return;
  }

  const bufferLength = analyser.frequencyBinCount;
  const dataArray = new Uint8Array(bufferLength);
  analyser.getByteTimeDomainData(dataArray);

  // Calculate RMS for Voice Activity Detection (VAD)
  let sumSquares = 0;
  for (let i = 0; i < bufferLength; i++) {
    const norm = (dataArray[i] - 128) / 128;
    sumSquares += norm * norm;
  }
  const rms = Math.sqrt(sumSquares / bufferLength);

  // When user speaks, capture an instantaneous fresh frame (<50ms latency)
  if (rms > 0.06 && isConnected && isVideoActive) {
    const now = Date.now();
    if (now - lastSpeechSnapTime > 1000) {
      lastSpeechSnapTime = now;
      console.log("🎙️ Speech detected: Capturing immediate zero-latency frame for ROSY...");
      captureAndSendFrame("speech_snap");
    }
  }

  canvasCtx.fillStyle = "rgba(11, 18, 34, 0.35)";
  canvasCtx.fillRect(0, 0, waveformCanvas.width, waveformCanvas.height);

  canvasCtx.lineWidth = 2;
  canvasCtx.strokeStyle = isConnected ? "#38bdf8" : "#475569";
  canvasCtx.beginPath();

  const sliceWidth = (waveformCanvas.width * 1.0) / bufferLength;
  let x = 0;

  for (let i = 0; i < bufferLength; i++) {
    const v = dataArray[i] / 128.0;
    const y = (v * waveformCanvas.height) / 2;

    if (i === 0) {
      canvasCtx.moveTo(x, y);
    } else {
      canvasCtx.lineTo(x, y);
    }
    x += sliceWidth;
  }

  canvasCtx.lineTo(waveformCanvas.width, waveformCanvas.height / 2);
  canvasCtx.stroke();
}
drawWaveform();

// ============================================================================
// PHASE 2: Real-Time Vision & Frame Capture Engine
// ============================================================================

async function startVideo(source) {
  try {
    // If video is already active with another source, stop it first
    if (videoStream) {
      stopVideo();
    }

    if (source === "camera") {
      videoStream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      });
      currentVideoSource = "camera";
      cameraBtnText.innerText = "Stop Camera";
      toggleCameraBtn.className = "py-2.5 px-3 rounded-lg bg-rose-950/60 hover:bg-rose-900/60 text-rose-300 border border-rose-800/60 transition flex items-center justify-center gap-1.5";
      screenBtnText.innerText = "Share Screen";
      toggleScreenBtn.className = "py-2.5 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700/60 transition flex items-center justify-center gap-1.5";
    } else if (source === "screen") {
      videoStream = await navigator.mediaDevices.getDisplayMedia({
        video: {
          cursor: "always",
          displaySurface: "monitor",
          frameRate: { ideal: 15 },
        },
      });
      currentVideoSource = "screen";
      screenBtnText.innerText = "Stop Sharing";
      toggleScreenBtn.className = "py-2.5 px-3 rounded-lg bg-rose-950/60 hover:bg-rose-900/60 text-rose-300 border border-rose-800/60 transition flex items-center justify-center gap-1.5";
      cameraBtnText.innerText = "Enable Camera";
      toggleCameraBtn.className = "py-2.5 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700/60 transition flex items-center justify-center gap-1.5";
      
      // Handle user stopping screen share via native browser bar
      videoStream.getVideoTracks()[0].onended = () => {
        stopVideo();
      };
    }

    videoPreview.srcObject = videoStream;
    videoPreview.classList.remove("hidden");
    videoPlaceholder.classList.add("hidden");
    isVideoActive = true;
    inspectFrameBtn.disabled = !isConnected;

    switchDeckTab("visual");
    updateVisionStatus(true);
    updateVisionMode();

    if (window.electronAPI && window.electronAPI.notify_state_update) {
      window.electronAPI.notify_state_update({
        isCamera: currentVideoSource === "camera",
        isScreen: currentVideoSource === "screen"
      });
    }

  } catch (err) {
    console.error(`Failed to start ${source}:`, err);
    alert(`Could not access ${source}: ${err.message}`);
    stopVideo();
  }
}

function stopVideo() {
  if (videoStream) {
    videoStream.getTracks().forEach((track) => track.stop());
    videoStream = null;
  }
  if (visionStreamInterval) {
    clearInterval(visionStreamInterval);
    visionStreamInterval = null;
  }

  videoPreview.srcObject = null;
  videoPreview.classList.add("hidden");
  videoPlaceholder.classList.remove("hidden");
  isVideoActive = false;
  inspectFrameBtn.disabled = true;

  cameraBtnText.innerText = "Enable Camera";
  toggleCameraBtn.className = "py-2.5 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700/60 transition flex items-center justify-center gap-1.5";
  screenBtnText.innerText = "Share Screen";
  toggleScreenBtn.className = "py-2.5 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700/60 transition flex items-center justify-center gap-1.5";

  updateVisionStatus(false);

  if (window.electronAPI && window.electronAPI.notify_state_update) {
    window.electronAPI.notify_state_update({
      isCamera: false,
      isScreen: false
    });
  }
}

function updateVisionStatus(active) {
  if (active) {
    visionStatus.innerText = currentVideoSource === "camera" ? "Webcam Active" : "Screen Active";
    visionStatus.className = "text-cyan-400 font-semibold";
    visionActiveBadge.classList.remove("hidden");
    visionActiveBadge.classList.add("flex");
  } else {
    visionStatus.innerText = "Inactive";
    visionStatus.className = "text-slate-400 font-semibold";
    visionActiveBadge.classList.add("hidden");
    visionActiveBadge.classList.remove("flex");
  }
}

function updateVisionMode() {
  const mode = visionModeSelect.value;
  visionModeLabel.innerText = `${currentVideoSource === "camera" ? "Webcam" : "Screen"} • ${mode === "stream" ? "Adaptive Stream" : "Snapshot (On-Demand)"}`;

  if (visionStreamInterval) {
    clearInterval(visionStreamInterval);
    visionStreamInterval = null;
  }

  if (isVideoActive && isConnected && mode === "stream") {
    // Send 1 high-acuity frame every 1.5s to ensure viewport scrolls and price tags propagate rapidly
    visionStreamInterval = setInterval(() => {
      captureAndSendFrame("stream");
    }, 1500);
  }
}

/**
 * Captures current video frame using Adaptive Modality Profiles:
 * - Screen Share: 1920px max dimension, 0.92 JPEG quality, high bicubic smoothing
 *   (Crucial for optical character recognition of highlighted text, prices, numbers, and UI elements)
 * - Camera: 640px max dimension, 0.65 JPEG quality, medium smoothing
 *   (Low token weight and minimal latency for physical hand-held objects)
 */
function captureAndSendFrame(mode = "snapshot") {
  if (!isVideoActive || !videoPreview.videoWidth || !ws || ws.readyState !== WebSocket.OPEN) {
    return;
  }

  const isScreen = currentVideoSource === "screen";
  const maxDim = isScreen ? 1920 : 640;
  const quality = isScreen ? 0.92 : 0.65;

  const vw = videoPreview.videoWidth;
  const vh = videoPreview.videoHeight;
  let targetW = vw;
  let targetH = vh;

  if (vw > maxDim || vh > maxDim) {
    if (vw >= vh) {
      targetW = maxDim;
      targetH = Math.round((vh * maxDim) / vw);
    } else {
      targetH = maxDim;
      targetW = Math.round((vw * maxDim) / vh);
    }
  }

  visionCanvas.width = targetW;
  visionCanvas.height = targetH;

  // High-fidelity bicubic smoothing for screen readability
  visionCtx.imageSmoothingEnabled = true;
  visionCtx.imageSmoothingQuality = isScreen ? "high" : "medium";
  visionCtx.drawImage(videoPreview, 0, 0, targetW, targetH);

  // If sharing the current browser window/tab and the mouse is actively inside it,
  // draw a crisp high-visibility pointer reticle and arrow onto the canvas frame.
  // This overcomes Chromium's tab-capture limitation where OS hardware cursors are stripped.
  if (isScreen && clientMousePos.visible && document.hasFocus()) {
    const scaleX = targetW / window.innerWidth;
    const scaleY = targetH / window.innerHeight;
    const cx = clientMousePos.x * scaleX;
    const cy = clientMousePos.y * scaleY;

    visionCtx.save();
    // High-visibility neon target halo around the cursor point
    visionCtx.beginPath();
    visionCtx.arc(cx, cy, 12, 0, 2 * Math.PI);
    visionCtx.strokeStyle = "rgba(56, 189, 248, 0.9)"; // Cyan ring
    visionCtx.lineWidth = 2.5;
    visionCtx.stroke();

    // Standard arrow pointer
    visionCtx.beginPath();
    visionCtx.moveTo(cx, cy);
    visionCtx.lineTo(cx, cy + 18);
    visionCtx.lineTo(cx + 5, cy + 14);
    visionCtx.lineTo(cx + 10, cy + 22);
    visionCtx.lineTo(cx + 13, cy + 20);
    visionCtx.lineTo(cx + 8, cy + 12);
    visionCtx.lineTo(cx + 15, cy + 12);
    visionCtx.closePath();
    visionCtx.fillStyle = "#ffffff";
    visionCtx.fill();
    visionCtx.strokeStyle = "#000000";
    visionCtx.lineWidth = 1.5;
    visionCtx.stroke();
    visionCtx.restore();
  }

  // Modality-adaptive JPEG compression
  const dataUrl = visionCanvas.toDataURL("image/jpeg", quality);
  const base64Data = dataUrl.split(",")[1];

  // Send multimodal frame to ROSY gateway
  ws.send(JSON.stringify({
    type: "frame",
    data: base64Data,
    mode: mode,
  }));

  framesSentCount++;
  frameCounter.innerText = `${framesSentCount} frame${framesSentCount === 1 ? "" : "s"} sent`;

  // Shutter flash visual feedback
  triggerShutterFlash();
}

function triggerShutterFlash() {
  shutterFlash.classList.remove("shutter-flash");
  void shutterFlash.offsetWidth; // Trigger reflow
  shutterFlash.classList.add("shutter-flash");
}

// ============================================================================
// Core Session Lifecycle & Audio Pipeline
// ============================================================================

async function connectSession() {
  try {
    updateStatus("Connecting...", "text-amber-400");

    // 1. Microphone capture: Exclusively handled by Companion Widget in Electron desktop mode
    if (window.electronAPI) {
      console.log("Settings window running in lightweight dashboard observer mode (mic managed by Companion Widget).");
    } else {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        audioContext = new AudioCtx();
        await audioContext.audioWorklet.addModule("/public/pcm-processor.js");

        micStream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });

        const micSource = audioContext.createMediaStreamSource(micStream);
        workletNode = new AudioWorkletNode(audioContext, "pcm-processor");

        // Set up Analyser for visualizer
        analyser = audioContext.createAnalyser();
        analyser.fftSize = 512;
        micSource.connect(analyser);
        micSource.connect(workletNode);

        // Forward 16kHz PCM chunks from worklet to WebSocket (gated by Standby mode)
        workletNode.port.onmessage = (e) => {
          if (ws && ws.readyState === WebSocket.OPEN && !isStandbyMode) {
            ws.send(e.data);
          }
        };
      } catch (micErr) {
        console.log("Web browser mic capture notice:", micErr);
      }
    }

    // 2. Open WebSocket to ROSY Gateway (identified as dashboard role)
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws?role=dashboard`;
    ws = new WebSocket(wsUrl);
    ws.binaryType = "arraybuffer";

    ws.onopen = () => {
      isConnected = true;
      updateStatus("Live Synced", "text-emerald-400");
      if (btnText) btnText.innerText = "Live Voice Stream: Active";
      if (btnIcon) btnIcon.className = "w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse";
      if (toggleBtn) {
        toggleBtn.className = "hidden";
      }
      if (orbCore) orbCore.className = "relative w-20 h-20 rounded-full bg-gradient-to-tr from-cyan-400 via-sky-500 to-emerald-500 flex items-center justify-center shadow-[0_0_35px_rgba(56,189,248,0.7)] transition-all duration-300 scale-105";

      if (isVideoActive) {
        inspectFrameBtn.disabled = false;
        updateVisionMode();
      }
    };

    // Handle incoming messages from ROSY
    ws.onmessage = (event) => {
      // Binary data is 24kHz PCM audio from ROSY
      if (event.data instanceof ArrayBuffer) {
        pcmPlayer.feed(event.data);
        return;
      }

      // Text data is JSON metadata (transcripts, actions, interrupts, frame_ack)
      try {
        const msg = JSON.parse(event.data);

        if (msg.type === "init_sync") {
          console.log("Unified initial state sync received:", msg);
          if (Array.isArray(msg.history) && msg.history.length > 0) {
            transcriptFeed.innerHTML = "";
            msg.history.forEach(item => {
              appendTranscript(item.role, item.text, true);
            });
          }
          if (typeof msg.is_standby === "boolean") {
            handleStandbyChange(msg.is_standby);
          }
          updateStatus("Live Synced", "text-emerald-400");
          if (btnText) btnText.innerText = "Live Voice Stream: Active";
          if (btnIcon) btnIcon.className = "w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse";
          return;
        }

        if (msg.type === "transcript") {
          appendTranscript(msg.role, msg.text, msg.final);
        } else if (msg.type === "frame_ack") {
          console.log(`👁️ Frame acknowledged by model: ${msg.bytes} bytes (${msg.mode})`);
        } else if (msg.type === "interrupted") {
          console.log("⚡ Barge-in detected: halting audio playback.");
          pcmPlayer.interrupt();
          showInterruptBadge();
        } else if (msg.type === "action") {
          appendActionLog(msg);
          if (activeAppStatus && msg.tool) {
            activeAppStatus.innerText = `Active: ${msg.tool}`;
          }
        } else if (msg.type === "browser_viewport") {
          const browserImg = document.getElementById("browserPreview");
          const bPlaceholder = document.getElementById("browserPlaceholder");
          const cBadge = document.getElementById("computerActiveBadge");

          if (browserImg && msg.data) {
            browserImg.src = "data:image/jpeg;base64," + msg.data;
            browserImg.classList.remove("hidden");
            if (bPlaceholder) {
              bPlaceholder.classList.add("hidden");
            }
            if (cBadge) {
              cBadge.classList.remove("hidden");
              cBadge.classList.add("flex");
            }
            if (activeAppStatus) {
              activeAppStatus.innerText = "Browser Viewport Synced";
            }
            switchDeckTab("computer");
          }
        } else if (msg.type === "connection_retry") {
          updateStatus(`Re-syncing link (${msg.attempt}/${msg.max_retries})...`, "text-amber-400");
          appendActionLog({
            tool: "LIVE STREAM",
            status: "executing",
            message: msg.message || "Network latency during live handshake. Re-engaging upstream link...",
          });
        } else if (msg.type === "standby") {
          handleStandbyChange(msg.active);
        } else if (msg.type === "permission_request") {
          showPermissionModal(msg);
        } else if (msg.type === "permission_resolved") {
          if (msg.reason === "timeout") {
            appendActionLog({
              tool: "SECURITY PERMISSION",
              status: "failed",
              message: "Action cancelled: timed out without confirmation.",
            });
          }
          hidePermissionModal();
        } else if (msg.type === "error") {
          const isTimeout = msg.message && (msg.message.includes("timed out") || msg.message.includes("handshake"));
          if (isTimeout) {
            appendSystemNotice(`Notice: Transient network delay. ${msg.message}`);
          } else {
            appendSystemNotice(`Error: ${msg.message}`);
          }
        }
      } catch (err) {
        console.error("Failed to parse message:", err);
      }
    };

    ws.onerror = (err) => {
      console.error("WebSocket error:", err);
      updateStatus("Connection Error", "text-rose-400");
    };

    ws.onclose = () => {
      disconnectSession();
    };

  } catch (err) {
    console.error("Failed to initialize live session:", err);
    alert(`Could not start session: ${err.message}. Please check microphone permissions and GEMINI_API_KEY.`);
    disconnectSession();
  }
}

// Disconnect & Clean Up
function disconnectSession() {
  isConnected = false;
  inspectFrameBtn.disabled = true;
  hidePermissionModal();

  if (visionStreamInterval) {
    clearInterval(visionStreamInterval);
    visionStreamInterval = null;
  }

  updateStatus("Disconnected", "text-amber-400");
  if (btnText) btnText.innerText = "Reconnecting...";
  if (btnIcon) btnIcon.className = "w-2.5 h-2.5 rounded-full bg-amber-400";
  if (toggleBtn) toggleBtn.className = "hidden";
  if (orbCore) orbCore.className = "relative w-20 h-20 rounded-full bg-gradient-to-tr from-cyan-400 via-sky-500 to-indigo-600 flex items-center justify-center shadow-[0_0_30px_rgba(56,189,248,0.4)] transition-all duration-300";

  if (ws) {
    ws.close();
    ws = null;
  }
  if (micStream) {
    micStream.getTracks().forEach((track) => track.stop());
    micStream = null;
  }
  if (audioContext) {
    audioContext.close();
    audioContext = null;
  }
  if (pcmPlayer) {
    pcmPlayer.interrupt();
  }
  analyser = null;
}

function updateStatus(text, colorClass) {
  connectionStatus.innerText = text;
  connectionStatus.className = `font-semibold ${colorClass}`;
}

// Standby Mode Lifecycle Management & Local Wake-Word Engine
let isStandbyMode = false;
let standbyRecognizer = null;

function startStandbyWakeWordListener() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) return;
  try {
    if (standbyRecognizer) {
      standbyRecognizer.abort();
    }
    standbyRecognizer = new SpeechRec();
    standbyRecognizer.continuous = true;
    standbyRecognizer.interimResults = true;
    standbyRecognizer.lang = "en-US";
    standbyRecognizer.onresult = (evt) => {
      for (let i = evt.resultIndex; i < evt.results.length; i++) {
        const transcript = evt.results[i][0].transcript.toLowerCase();
        if (/(hey\s+)?(rosie|rosy|rose)|wake\s*up/i.test(transcript)) {
          console.log("☀️ Wake phrase detected locally in standby:", transcript);
          triggerWakeUp();
          break;
        }
      }
    };
    standbyRecognizer.onerror = (e) => {
      console.debug("Standby recognizer note:", e);
    };
    standbyRecognizer.onend = () => {
      if (isStandbyMode && isConnected) {
        try { standbyRecognizer.start(); } catch (err) {}
      }
    };
    standbyRecognizer.start();
  } catch (err) {
    console.debug("Wake listener init note:", err);
  }
}

function stopStandbyWakeWordListener() {
  if (standbyRecognizer) {
    try {
      standbyRecognizer.abort();
    } catch (e) {}
    standbyRecognizer = null;
  }
}

function triggerWakeUp() {
  if (!isStandbyMode) return;
  stopStandbyWakeWordListener();
  handleStandbyChange(false);
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: "wake_up" }));
  }
}

function handleStandbyChange(isStandby) {
  isStandbyMode = isStandby;
  if (companionRenderer) {
    companionRenderer.setState(isStandby ? "standby" : "idle");
  }
  if (isStandby) {
    updateStatus("Standby (Asleep)", "text-indigo-400");
    if (orbCore) orbCore.className = "relative w-20 h-20 rounded-full bg-gradient-to-tr from-indigo-900 via-purple-950 to-slate-900 flex items-center justify-center shadow-[0_0_20px_rgba(99,102,241,0.25)] border border-indigo-500/40 transition-all duration-500 scale-95 cursor-pointer";
    appendSystemNotice("💤 Rosie is on Standby. Say 'Hey Rosie' or tap the orb to wake her up.");
    startStandbyWakeWordListener();
  } else {
    stopStandbyWakeWordListener();
    updateStatus("Connected & Active", "text-emerald-400");
    if (orbCore) orbCore.className = "relative w-20 h-20 rounded-full bg-gradient-to-tr from-cyan-400 via-sky-500 to-emerald-500 flex items-center justify-center shadow-[0_0_35px_rgba(56,189,248,0.7)] transition-all duration-300 scale-105";
    appendSystemNotice("☀️ Rosie is awake and listening!");
  }
}

// Allow tapping Orb or Canvas to wake from standby
if (orbCore) {
  orbCore.addEventListener("click", () => {
    if (isStandbyMode) triggerWakeUp();
  });
}
if (companionCanvasEl) {
  companionCanvasEl.addEventListener("click", () => {
    if (isStandbyMode) triggerWakeUp();
  });
}

// Transcript UI Rendering with Strict Deduplication
let currentBubble = null;
let currentRole = null;
let lastFinishedText = { user: "", rosy: "" };

function appendTranscript(role, text, isFinal) {
  if (!text || !text.trim()) return;
  const cleanText = text.trim();

  // Deduplication guard: ignore identical re-emitted final messages from runner/stream
  if (isFinal && lastFinishedText[role] === cleanText) {
    return;
  }

  if (currentRole !== role || !currentBubble) {
    // If the text matches what was just displayed, don't create a new bubble
    if (lastFinishedText[role] === cleanText) {
      return;
    }

    turnCount++;
    messageCount.innerText = `${turnCount} turns`;

    const wrapper = document.createElement("div");
    wrapper.className = `flex flex-col ${role === "user" ? "items-end" : "items-start"}`;

    const label = document.createElement("span");
    label.className = "text-[10px] font-semibold text-slate-500 uppercase tracking-wider mb-1 px-1";
    label.innerText = role === "user" ? "You" : "ROSY";

    const bubble = document.createElement("div");
    bubble.className = role === "user"
      ? "max-w-[85%] rounded-2xl rounded-tr-sm bg-cyan-500/15 backdrop-blur-xl border border-cyan-400/35 px-4 py-2.5 text-cyan-100 text-sm shadow-[0_4px_20px_rgba(56,189,248,0.15)] leading-relaxed"
      : "max-w-[85%] rounded-2xl rounded-tl-sm bg-white/[0.08] backdrop-blur-xl border border-white/20 px-4 py-2.5 text-slate-100 text-sm shadow-[0_4px_20px_rgba(0,0,0,0.3)] leading-relaxed";

    bubble.innerText = cleanText;
    wrapper.appendChild(label);
    wrapper.appendChild(bubble);
    transcriptFeed.appendChild(wrapper);

    currentBubble = bubble;
    currentRole = role;
  } else {
    currentBubble.innerText = cleanText;
  }

  if (isFinal) {
    lastFinishedText[role] = cleanText;
    currentBubble = null;
    currentRole = null;
  }

  transcriptFeed.scrollTop = transcriptFeed.scrollHeight;
}

function showInterruptBadge() {
  const badge = document.createElement("div");
  badge.className = "text-center my-1";
  badge.innerHTML = `<span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[10px] font-medium bg-amber-950/60 text-amber-300 border border-amber-800/50">⚡ Interrupted by user</span>`;
  transcriptFeed.appendChild(badge);
  transcriptFeed.scrollTop = transcriptFeed.scrollHeight;
}

function appendActionLog(action) {
  const activeStatuses = ["executing", "opening_window", "navigating", "loading"];
  const existing = Array.from(actionFeed.children).find(
    (el) => el.dataset.tool === action.tool && activeStatuses.includes(el.dataset.status)
  );
  
  const getBadgeClass = (status) => {
    if (status === "completed") {
      return "status-badge text-[10px] px-2 py-0.5 rounded bg-emerald-950/70 text-emerald-300 border border-emerald-800/60 font-mono";
    }
    if (status === "loading") {
      return "status-badge text-[10px] px-2 py-0.5 rounded bg-amber-950/70 text-amber-300 border border-amber-800/60 font-mono animate-pulse";
    }
    if (activeStatuses.includes(status)) {
      return "status-badge text-[10px] px-2 py-0.5 rounded bg-cyan-950/70 text-cyan-300 border border-cyan-800/60 font-mono animate-pulse";
    }
    return "status-badge text-[10px] px-2 py-0.5 rounded bg-rose-950/70 text-rose-300 border border-rose-800/60 font-mono";
  };

  const getDotClass = (status) => {
    if (status === "completed") return "status-dot w-1.5 h-1.5 rounded-full bg-emerald-400";
    if (status === "loading") return "status-dot w-1.5 h-1.5 rounded-full bg-amber-400 animate-ping";
    if (activeStatuses.includes(status)) return "status-dot w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse";
    return "status-dot w-1.5 h-1.5 rounded-full bg-rose-400";
  };

  if (existing) {
    existing.dataset.status = action.status;
    const badge = existing.querySelector(".status-badge");
    const dot = existing.querySelector(".status-dot");
    const msgEl = existing.querySelector(".status-message");

    if (badge) {
      badge.innerText = action.status.replace("_", " ");
      badge.className = getBadgeClass(action.status);
    }
    if (dot) {
      dot.className = getDotClass(action.status);
    }
    if (action.message && msgEl) {
      msgEl.innerText = action.message;
      msgEl.classList.remove("hidden");
    }
    return;
  }

  const item = document.createElement("div");
  item.dataset.tool = action.tool;
  item.dataset.status = action.status;
  item.className = "p-2 rounded-lg bg-slate-950/80 border border-slate-800 text-xs";
  
  const displayMsg = action.message ? action.message : "";
  const msgHidden = displayMsg ? "" : "hidden";

  item.innerHTML = `
    <div class="flex items-center justify-between">
      <div class="flex items-center gap-2">
        <span class="${getDotClass(action.status)}"></span>
        <span class="font-mono text-cyan-300">${action.tool}</span>
      </div>
      <span class="${getBadgeClass(action.status)}">${action.status.replace("_", " ")}</span>
    </div>
    <div class="status-message text-[11px] text-slate-400 mt-1 pl-3.5 border-l border-slate-800 ${msgHidden}">
      ${displayMsg}
    </div>
  `;
  actionFeed.prepend(item);
}

function appendSystemNotice(notice) {
  const item = document.createElement("div");
  item.className = "p-2 rounded bg-rose-950/50 border border-rose-900 text-rose-300 text-xs text-center";
  item.innerText = notice;
  transcriptFeed.appendChild(item);
}

// Button Events
if (toggleBtn) {
  toggleBtn.addEventListener("click", () => {
    if (isConnected) {
      disconnectSession();
    } else {
      connectSession();
    }
  });
}

// Auto-Connect Unified Session on Page Load (Synchronizes with Companion Widget)
window.addEventListener("DOMContentLoaded", () => {
  setTimeout(() => {
    if (!isConnected) {
      console.log("Auto-connecting unified dashboard session to ROSY gateway...");
      connectSession();
    }
  }, 200);
});

// Phase 2 Vision Button Events
toggleCameraBtn.addEventListener("click", () => {
  if (isVideoActive && currentVideoSource === "camera") {
    stopVideo();
  } else {
    startVideo("camera");
  }
});

toggleScreenBtn.addEventListener("click", () => {
  if (isVideoActive && currentVideoSource === "screen") {
    stopVideo();
  } else {
    startVideo("screen");
  }
});

visionModeSelect.addEventListener("change", () => {
  updateVisionMode();
});

inspectFrameBtn.addEventListener("click", () => {
  captureAndSendFrame("snapshot");
});

// Security Permission Modal Logic
function showPermissionModal(data) {
  activePermissionRequestId = data.request_id;
  if (permActionName) permActionName.innerText = `Action: ${data.action}`;
  if (permDescription) permDescription.innerText = data.description || "ROSY is requesting permission to execute an irreversible action.";
  
  if (permDetails) {
    if (data.details && Object.keys(data.details).length > 0) {
      permDetails.innerText = JSON.stringify(data.details, null, 2);
      permDetails.classList.remove("hidden");
    } else {
      permDetails.classList.add("hidden");
    }
  }

  // Start countdown timer
  let remaining = Math.round(data.timeout || 35);
  if (permCountdown) permCountdown.innerText = `${remaining}s`;
  if (permissionCountdownTimer) clearInterval(permissionCountdownTimer);

  permissionCountdownTimer = setInterval(() => {
    remaining -= 1;
    if (remaining <= 0) {
      clearInterval(permissionCountdownTimer);
      // Auto-terminate irreversible task upon timeout
      sendPermissionDecision(false, "timeout");
    } else if (permCountdown) {
      permCountdown.innerText = `${remaining}s`;
    }
  }, 1000);

  if (permissionModal) {
    permissionModal.classList.remove("hidden");
  }

  appendActionLog({
    tool: `SECURITY PERMISSION: ${data.action}`,
    status: "executing",
    message: data.description,
  });
}

function hidePermissionModal() {
  if (permissionCountdownTimer) {
    clearInterval(permissionCountdownTimer);
    permissionCountdownTimer = null;
  }
  activePermissionRequestId = null;
  if (permissionModal) {
    permissionModal.classList.add("hidden");
  }
}

function sendPermissionDecision(approved, reason = "") {
  if (!activePermissionRequestId || !ws || ws.readyState !== WebSocket.OPEN) {
    hidePermissionModal();
    return;
  }

  const reqId = activePermissionRequestId;
  ws.send(JSON.stringify({
    type: "permission_response",
    request_id: reqId,
    approved: Boolean(approved),
    reason: reason,
  }));

  const msg = reason === "timeout"
    ? "Action terminated: Countdown expired without confirmation. Irreversible task safely aborted & reverted."
    : (approved ? "User approved irreversible action." : "User aborted irreversible action.");

  appendActionLog({
    tool: "SECURITY PERMISSION",
    status: approved ? "completed" : "failed",
    message: msg,
  });

  hidePermissionModal();
}

if (btnApprovePerm) {
  btnApprovePerm.addEventListener("click", () => sendPermissionDecision(true));
}
if (btnDenyPerm) {
  btnDenyPerm.addEventListener("click", () => sendPermissionDecision(false));
}
