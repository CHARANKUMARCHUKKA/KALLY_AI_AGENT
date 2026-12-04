/* KALLY DESKTOP HUD CONTROLLER */

// Audio Synthesizer for instant futuristic UI sounds
class AudioSynth {
  constructor() {
    this.ctx = null;
  }

  init() {
    if (!this.ctx) {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioContext();
    }
  }

  playChime(freq = 880, type = 'sine', duration = 0.15) {
    try {
      this.init();
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, this.ctx.currentTime);
      gain.gain.setValueAtTime(0.08, this.ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + duration);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start();
      osc.stop(this.ctx.currentTime + duration);
    } catch (e) {
      // Audio context might be restricted before user gesture
    }
  }

  startupSound() {
    [523.25, 659.25, 783.99, 1046.50].forEach((freq, idx) => {
      setTimeout(() => this.playChime(freq, 'triangle', 0.25), idx * 120);
    });
  }
}

const synth = new AudioSynth();

// State & UI Elements
let ws = null;
let isListening = false;
let recognition = null;
let currentVisualizerAnim = null;

const coreIndicator = document.getElementById('coreIndicator');
const coreStatusText = document.getElementById('coreStatusText');
const coreStateLabel = document.getElementById('coreStateLabel');
const arcCore = document.getElementById('arcCore');
const terminalLog = document.getElementById('terminalLog');
const userInput = document.getElementById('userInput');
const sendBtn = document.getElementById('sendBtn');
const micBtn = document.getElementById('micBtn');
const ttsAudio = document.getElementById('ttsAudio');
const approvalBanner = document.getElementById('approvalBanner');
const approvalText = document.getElementById('approvalText');
const confirmActionBtn = document.getElementById('confirmActionBtn');
const cancelActionBtn = document.getElementById('cancelActionBtn');
const visualizerCanvas = document.getElementById('visualizerCanvas');
const vCtx = visualizerCanvas.getContext('2d');

// Gauges
const cpuVal = document.getElementById('cpuVal');
const cpuBar = document.getElementById('cpuBar');
const ramVal = document.getElementById('ramVal');
const ramBar = document.getElementById('ramBar');
const ramDetail = document.getElementById('ramDetail');
const gpuDetail = document.getElementById('gpuDetail');
const diskDetail = document.getElementById('diskDetail');
const diskCDetail = document.getElementById('diskCDetail');
const batteryDetail = document.getElementById('batteryDetail');

// Clock
function updateClock() {
  const now = new Date();
  document.getElementById('clockDisplay').textContent = now.toTimeString().split(' ')[0];
  document.getElementById('dateDisplay').textContent = now.toLocaleDateString('en-US', {
    weekday: 'short', month: 'short', day: 'numeric', year: 'numeric'
  }).toUpperCase();
}
setInterval(updateClock, 1000);
updateClock();

// Connect WebSocket
function connectWebSocket() {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${protocol}//${window.location.host}/ws`;
  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    coreIndicator.style.backgroundColor = 'var(--neon-cyan)';
    coreIndicator.style.boxShadow = '0 0 10px var(--neon-cyan)';
    coreStatusText.textContent = 'CORE LINKED';
    logMessage('SYSTEM', 'Neural uplink established with Kally Core.');
    synth.startupSound();
    requestTelemetry();
  };

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    handleServerMessage(data);
  };

  ws.onclose = () => {
    coreIndicator.style.backgroundColor = 'var(--neon-red)';
    coreIndicator.style.boxShadow = '0 0 10px var(--neon-red)';
    coreStatusText.textContent = 'OFFLINE (RETRYING)';
    setState('OFFLINE');
    setTimeout(connectWebSocket, 2500);
  };
}

function handleServerMessage(msg) {
  switch (msg.type) {
    case 'status':
      if (msg.data.assistant_name) {
        document.title = `${msg.data.assistant_name} // AI INTERFACE`;
      }
      break;

    case 'state_change':
      setState(msg.state);
      break;

    case 'assistant_message':
      logMessage('KALLY', msg.text, 'assistant');
      synth.playChime(1046, 'sine', 0.15);
      if (approvalBanner) {
        if (msg.requires_confirmation) {
          approvalText.textContent = msg.text;
          approvalBanner.classList.remove('hidden');
          synth.playChime(440, 'sawtooth', 0.18);
        } else {
          approvalBanner.classList.add('hidden');
        }
      }
      break;

    case 'play_audio':
      if (ttsAudio) {
        ttsAudio.src = msg.url;
        ttsAudio.play().catch(e => console.log('Audio autoplay blocked:', e));
      }
      break;

    case 'telemetry':
      updateTelemetryUI(msg.data);
      break;

    case 'bus_event':
      if (msg.event === 'notification_delivered') {
        const notif = msg.data || {};
        logMessage('ALERT', `[${(notif.category || 'NOTICE').toUpperCase()}] ${notif.title}: ${notif.message}`, 'system');
        synth.playChime(880, 'sawtooth', 0.2);
      } else if (msg.event === 'system_threshold_alert') {
        const st = (msg.data && msg.data.status) ? msg.data.status.toUpperCase() : 'ALERT';
        logMessage('WARNING', `System threshold anomaly: ${st}`, 'system');
      } else if (msg.event === 'proactive_briefing_delivered') {
        logMessage('BRIEFING', 'Executive briefing published to desktop stream.', 'system');
      }
      break;
  }
}

// State Manager
function setState(state) {
  coreStateLabel.textContent = state;
  arcCore.className = 'arc-core';

  if (state === 'LISTENING') {
    coreStateLabel.textContent = 'LISTENING // ACTIVE MIC';
    coreStateLabel.style.color = 'var(--neon-red)';
    arcCore.classList.add('listening');
  } else if (state === 'PROCESSING') {
    coreStateLabel.textContent = 'NEURAL PROCESSING';
    coreStateLabel.style.color = 'var(--neon-blue)';
    arcCore.classList.add('processing');
  } else if (state === 'SPEAKING') {
    coreStateLabel.textContent = 'SYNTHESIZING SPEECH';
    coreStateLabel.style.color = 'var(--neon-gold)';
    arcCore.classList.add('speaking');
  } else {
    coreStateLabel.textContent = 'STANDBY // READY';
    coreStateLabel.style.color = 'var(--neon-cyan)';
  }
}

// Log to Terminal
function logMessage(sender, text, type = 'system') {
  const entry = document.createElement('div');
  entry.className = `log-entry ${type}`;
  const time = new Date().toLocaleTimeString();
  entry.innerHTML = `<span class="log-time">[${time}] ${sender}:</span><span class="log-body">${text}</span>`;
  terminalLog.appendChild(entry);
  terminalLog.scrollTop = terminalLog.scrollHeight;
}

// User Actions
function sendUserMessage(text) {
  if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
  synth.playChime(580, 'triangle', 0.1);
  logMessage('YOU', text, 'user');
  ws.send(JSON.stringify({ type: 'user_message', text }));
  userInput.value = '';
}

function sendQuickCommand(cmd) {
  synth.playChime(750, 'sine', 0.12);
  sendUserMessage(cmd);
}

if (confirmActionBtn) {
  confirmActionBtn.addEventListener('click', () => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    approvalBanner.classList.add('hidden');
    logMessage('YOU', '[CONFIRMED ACTION]', 'user');
    ws.send(JSON.stringify({ type: 'confirm_action', approved: true }));
  });
}

if (cancelActionBtn) {
  cancelActionBtn.addEventListener('click', () => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    approvalBanner.classList.add('hidden');
    logMessage('YOU', '[CANCELLED ACTION]', 'user');
    ws.send(JSON.stringify({ type: 'confirm_action', approved: false }));
  });
}

// Telemetry
function requestTelemetry() {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'request_telemetry' }));
  }
}
setInterval(requestTelemetry, 3500);

function updateTelemetryUI(data) {
  if (!data) return;
  // CPU Circle (Circumference ~ 264)
  const cpuPct = Math.min(100, Math.max(0, data.cpu_percent));
  cpuVal.textContent = `${Math.round(cpuPct)}%`;
  const cpuOffset = 264 - (264 * cpuPct) / 100;
  cpuBar.style.strokeDashoffset = cpuOffset;

  // RAM Circle
  const ramPct = Math.min(100, Math.max(0, data.ram_percent));
  ramVal.textContent = `${Math.round(ramPct)}%`;
  const ramOffset = 264 - (264 * ramPct) / 100;
  ramBar.style.strokeDashoffset = ramOffset;

  ramDetail.textContent = `${data.ram_used_gb} / ${data.ram_total_gb} GB`;
  diskDetail.textContent = `${data.disk_free_gb} GB FREE`;
  if (diskCDetail) {
    const cNote = data.c_drive_warning ? ' (WARN: LOW)' : '';
    diskCDetail.textContent = `${data.disk_c_free_gb} GB FREE${cNote}`;
    if (data.c_drive_warning) {
      diskCDetail.style.color = 'var(--neon-gold)';
    }
  }

  if (gpuDetail) {
    if (data.gpu) {
      gpuDetail.textContent = `${data.gpu.temperature_c}°C | ${data.gpu.vram_used_mb} MB VRAM`;
    } else {
      gpuDetail.textContent = 'ONLINE (NOMINAL)';
    }
  }

  if (data.battery) {
    batteryDetail.textContent = `${data.battery.percent}% (${data.battery.power_plugged ? 'CHARGING' : 'BATTERY'})`;
  } else {
    batteryDetail.textContent = 'AC LINE DIRECT';
  }
}

// Visualizer Canvas Animation
function drawVisualizer() {
  vCtx.clearRect(0, 0, visualizerCanvas.width, visualizerCanvas.height);
  const bars = 48;
  const barWidth = visualizerCanvas.width / bars - 2;

  const isSpeaking = arcCore.classList.contains('speaking');
  const isProcessing = arcCore.classList.contains('processing');
  const isListeningNow = isListening || arcCore.classList.contains('listening');

  for (let i = 0; i < bars; i++) {
    let barHeight = 4;
    if (isSpeaking) {
      barHeight = Math.random() * 55 + 10;
    } else if (isProcessing) {
      barHeight = Math.sin((Date.now() / 150) + i) * 18 + 22;
    } else if (isListeningNow) {
      barHeight = Math.random() * 30 + 6;
    } else {
      barHeight = Math.sin((Date.now() / 400) + (i * 0.4)) * 5 + 7;
    }

    const x = i * (barWidth + 2);
    const y = (visualizerCanvas.height - barHeight) / 2;

    const grad = vCtx.createLinearGradient(0, y, 0, y + barHeight);
    if (isSpeaking) {
      grad.addColorStop(0, '#ffb700');
      grad.addColorStop(1, '#ff5500');
    } else {
      grad.addColorStop(0, '#00f3ff');
      grad.addColorStop(1, '#0066ff');
    }

    vCtx.fillStyle = grad;
    vCtx.fillRect(x, y, barWidth, barHeight);
  }
  requestAnimationFrame(drawVisualizer);
}
requestAnimationFrame(drawVisualizer);

// Web Speech Recognition for Push-to-Talk
function initSpeechRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    micBtn.title = 'Web Speech not supported in this browser. Use text input.';
    return;
  }

  recognition = new SpeechRecognition();
  recognition.continuous = false;
  recognition.interimResults = false;
  recognition.lang = 'en-US';

  recognition.onstart = () => {
    isListening = true;
    micBtn.classList.add('active');
    setState('LISTENING');
    synth.playChime(880, 'sine', 0.1);
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    if (transcript.trim()) {
      userInput.value = transcript;
      sendUserMessage(transcript);
    }
  };

  recognition.onerror = (event) => {
    console.log('Speech Recognition error:', event.error);
    isListening = false;
    micBtn.classList.remove('active');
    setState('READY');
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove('active');
    setState('READY');
  };
}

micBtn.addEventListener('click', () => {
  synth.init();
  if (!recognition) {
    initSpeechRecognition();
  }
  if (!recognition) {
    alert('Voice input requires a browser with Web Speech API (Edge/Chrome). You can also type directly in the console.');
    return;
  }

  if (isListening) {
    recognition.stop();
  } else {
    try {
      recognition.start();
    } catch (e) {
      console.log('Recognition restart:', e);
    }
  }
});

// Event Listeners
sendBtn.addEventListener('click', () => sendUserMessage(userInput.value));
userInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') {
    sendUserMessage(userInput.value);
  }
});

// Start WebSocket on Load
window.addEventListener('load', () => {
  connectWebSocket();
});

