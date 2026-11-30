import { api } from "./api.js";
import { BRAND_NAME, LOGO_SRC } from "./brand.js";
import { getLang, setLang, t, toggleLang } from "./i18n.js";
import { mountInputBar } from "./input_bar.js";
import { speakReply } from "./voice.js";

const chatState = {
  customers: [],
  samples: [],
  settings: null,
  activeOrderId: null,
  messages: [],
  mediaRecorder: null,
  recordingChunks: [],
  recordingStartMs: 0,
  playingAudio: null,
};

const els = {
  logo: document.getElementById("chat-logo"),
  shopName: document.getElementById("chat-shop-name"),
  tagline: document.getElementById("chat-tagline"),
  simText: document.getElementById("sim-wa-text"),
  ownerLink: document.getElementById("owner-app-link"),
  langBtn: document.getElementById("chat-lang-toggle"),
  custLabel: document.getElementById("chat-cust-label"),
  custSelect: document.getElementById("chat-customer-select"),
  recordBtn: document.getElementById("record-note-btn"),
  recordLabel: document.getElementById("record-note-label"),
  uploadLabel: document.getElementById("upload-audio-label"),
  uploadInput: document.getElementById("upload-audio-input"),
  samplesTitle: document.getElementById("samples-title"),
  samplesBox: document.getElementById("chat-samples"),
  thread: document.getElementById("chat-thread"),
  inputDock: document.getElementById("chat-input-dock"),
  skipLink: document.getElementById("chat-skip-link"),
};

let inputBar = null;

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function nowTime() {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

function formatDuration(sec) {
  const total = Math.max(1, Math.round(sec || 1));
  const mins = Math.floor(total / 60);
  const rem = total % 60;
  return `${mins}:${String(rem).padStart(2, "0")}`;
}

function applyLabels() {
  document.title = `${BRAND_NAME} — ${t("simulated_whatsapp")}`;
  if (LOGO_SRC) {
    els.logo.src = LOGO_SRC;
    els.logo.alt = `${BRAND_NAME} logo`;
    els.logo.hidden = false;
  }
  const shop = (chatState.settings && chatState.settings.shop_name) || BRAND_NAME;
  els.shopName.textContent = shop;
  els.tagline.textContent = t("tagline");
  els.simText.textContent = t("simulated_whatsapp");
  els.ownerLink.textContent = t("owner_app");
  els.skipLink.textContent = t("skip_to_content");
  els.custLabel.textContent = t("chat_customer_picker");
  els.uploadLabel.textContent = t("upload_audio");
  els.samplesTitle.textContent = t("sample_notes_title");
  els.recordLabel.textContent = chatState.mediaRecorder ? t("stop_recording") : t("record_note");

  const lang = getLang();
  els.langBtn.textContent = lang === "en" ? "EN | हिं" : "हिं | EN";
  els.langBtn.setAttribute("aria-pressed", String(lang === "hi"));

  if (inputBar) inputBar.updateLanguage();
  renderCustomerDropdown();
  renderThread();
}

function renderCustomerDropdown() {
  const prev = els.custSelect.value;
  els.custSelect.innerHTML = `<option value="">${escapeHtml(t("auto_detect_customer"))}</option>`;
  for (const c of chatState.customers) {
    const opt = document.createElement("option");
    opt.value = c.id;
    opt.textContent = c.locality ? `${c.name} (${c.locality})` : c.name;
    els.custSelect.appendChild(opt);
  }
  if (prev) els.custSelect.value = prev;
}

function renderSamples() {
  els.samplesBox.innerHTML = "";
  for (const s of chatState.samples) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-secondary sample-chip";
    btn.textContent = s.text;
    btn.addEventListener("click", () => {
      if (s.customer_id) els.custSelect.value = s.customer_id;
      sendCustomerText(s.text, s.input_type || "voice");
    });
    els.samplesBox.appendChild(btn);
  }
}

function waveformBarsHtml() {
  const heights = [10, 18, 24, 14, 22, 16, 26, 12, 20, 14, 24, 16, 10, 20];
  return `<div class="voice-wave" aria-hidden="true">${heights
    .map((h) => `<span style="height:${h}px;"></span>`)
    .join("")}</div>`;
}

function renderThread() {
  els.thread.innerHTML = "";

  const greetingRow = document.createElement("div");
  greetingRow.className = "bubble-row is-shop";
  greetingRow.innerHTML = `
    <div class="chat-bubble bubble-shop">
      <div>${escapeHtml(t("shop_greeting"))}</div>
      <div class="bubble-meta"><span>${escapeHtml(t("simulated_whatsapp"))}</span></div>
    </div>
  `;
  els.thread.appendChild(greetingRow);

  for (const msg of chatState.messages) {
    const row = document.createElement("div");
    row.className = `bubble-row ${msg.role === "customer" ? "is-customer" : "is-shop"}`;

    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${msg.role === "customer" ? "bubble-customer" : "bubble-shop"}`;

    if (msg.isVoice) {
      const voiceBox = document.createElement("div");
      voiceBox.className = "voice-note-box";
      const playBtn = document.createElement("button");
      playBtn.type = "button";
      playBtn.className = "btn btn-primary voice-play-btn";
      playBtn.setAttribute("aria-label", t("play_voice_note"));
      playBtn.textContent = "▶";
      playBtn.addEventListener("click", () => togglePlayVoiceNote(msg, playBtn));

      const waveWrap = document.createElement("div");
      waveWrap.innerHTML = waveformBarsHtml();

      const durSpan = document.createElement("span");
      durSpan.className = "voice-duration tabular-nums";
      durSpan.textContent = formatDuration(msg.durationSec || 3);

      voiceBox.append(playBtn, waveWrap, durSpan);
      bubble.appendChild(voiceBox);
    }

    if (msg.text) {
      const textDiv = document.createElement("div");
      textDiv.style.marginTop = msg.isVoice ? "8px" : "0";
      textDiv.textContent = msg.text;
      bubble.appendChild(textDiv);
    }

    const meta = document.createElement("div");
    meta.className = "bubble-meta";
    meta.innerHTML = `<span class="tabular-nums">${escapeHtml(msg.time)}</span>`;
    bubble.appendChild(meta);
    row.appendChild(bubble);

    if (msg.clarifications && msg.clarifications.length > 0) {
      const chips = document.createElement("div");
      chips.className = "quick-chips";
      const q = msg.clarifications[0];
      for (const opt of q.options || []) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "quick-chip";
        chip.textContent = opt.label;
        chip.addEventListener("click", () => sendCustomerText(opt.value, "text", opt.label));
        chips.appendChild(chip);
      }
      row.appendChild(chips);
    }

    els.thread.appendChild(row);
  }
}

function togglePlayVoiceNote(msg, btn) {
  if (chatState.playingAudio) {
    chatState.playingAudio.pause();
    chatState.playingAudio = null;
  }
  if (msg.audioUrl) {
    const audio = new Audio(msg.audioUrl);
    chatState.playingAudio = audio;
    btn.textContent = "❚❚";
    btn.setAttribute("aria-label", t("pause_voice_note"));
    audio.onended = () => {
      btn.textContent = "▶";
      btn.setAttribute("aria-label", t("play_voice_note"));
      chatState.playingAudio = null;
    };
    audio.play().catch(() => {});
  } else if ("speechSynthesis" in window && msg.text) {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(msg.text);
    utter.lang = getLang() === "hi" ? "hi-IN" : "en-IN";
    window.speechSynthesis.speak(utter);
  }
}

function appendReplyFromResponse(res) {
  const lang = getLang();
  const text = lang === "hi" ? res.reply_hi : res.reply_en;
  if (res.needs_clarification && res.order) {
    chatState.activeOrderId = res.order.id;
  } else {
    chatState.activeOrderId = null;
  }
  chatState.messages.push({
    role: "shop",
    text,
    time: nowTime(),
    clarifications: res.needs_clarification ? res.clarifications : [],
  });
  renderThread();
  if (res.should_speak) {
    speakReply(text, { lang, enabled: true });
  }
}

async function sendCustomerText(text, inputType = "text", displayText = null) {
  chatState.messages.push({
    role: "customer",
    text: displayText || text,
    isVoice: inputType === "voice",
    durationSec: Math.max(2, Math.round(text.length / 10)),
    time: nowTime(),
  });
  renderThread();

  try {
    const res = await api.sendMessage({
      text,
      channel: "customer",
      input_type: inputType,
      customer_id: els.custSelect.value || null,
      order_id: chatState.activeOrderId,
    });
    appendReplyFromResponse(res);
  } catch (err) {
    chatState.messages.push({
      role: "shop",
      text: err.message || t("error_generic"),
      time: nowTime(),
    });
    renderThread();
  }
}

async function uploadAudioBlob(blob, filename, durationSec) {
  const audioUrl = URL.createObjectURL(blob);
  const fd = new FormData();
  fd.append("file", blob, filename);
  fd.append("channel", "customer");
  if (els.custSelect.value) fd.append("customer_id", els.custSelect.value);
  if (chatState.activeOrderId) fd.append("order_id", chatState.activeOrderId);

  const pendingMsg = {
    role: "customer",
    text: t("processing"),
    isVoice: true,
    audioUrl,
    durationSec,
    time: nowTime(),
  };
  chatState.messages.push(pendingMsg);
  renderThread();

  try {
    const res = await fetch("/api/voice/order", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || t("error_generic"));
    pendingMsg.text = data.transcript;
    appendReplyFromResponse(data.response);
  } catch (err) {
    pendingMsg.text = "";
    chatState.messages.push({
      role: "shop",
      text: err.message || t("error_generic"),
      time: nowTime(),
    });
    renderThread();
  }
}

async function toggleRecording() {
  if (chatState.mediaRecorder) {
    chatState.mediaRecorder.stop();
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
    chatState.messages.push({ role: "shop", text: t("recorder_unavailable"), time: nowTime() });
    renderThread();
    return;
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream);
    chatState.mediaRecorder = rec;
    chatState.recordingChunks = [];
    chatState.recordingStartMs = Date.now();
    els.recordBtn.setAttribute("aria-pressed", "true");
    els.recordLabel.textContent = t("stop_recording");

    rec.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) chatState.recordingChunks.push(e.data);
    };
    rec.onstop = async () => {
      const durationSec = Math.max(1, Math.round((Date.now() - chatState.recordingStartMs) / 1000));
      const blob = new Blob(chatState.recordingChunks, { type: rec.mimeType || "audio/webm" });
      stream.getTracks().forEach((tr) => tr.stop());
      chatState.mediaRecorder = null;
      els.recordBtn.setAttribute("aria-pressed", "false");
      els.recordLabel.textContent = t("record_note");
      await uploadAudioBlob(blob, "voice-note.webm", durationSec);
    };
    rec.start();
  } catch {
    chatState.mediaRecorder = null;
    chatState.messages.push({ role: "shop", text: t("recorder_unavailable"), time: nowTime() });
    renderThread();
  }
}

async function init() {
  setLang(getLang());
  inputBar = mountInputBar(els.inputDock, {
    onSubmit: (text, mode) => sendCustomerText(text, mode),
  });

  els.langBtn.addEventListener("click", () => {
    toggleLang();
    applyLabels();
  });
  els.recordBtn.addEventListener("click", toggleRecording);
  els.uploadInput.addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    await uploadAudioBlob(file, file.name, 4);
    els.uploadInput.value = "";
  });

  try {
    const [customers, samples, settings] = await Promise.all([
      api.getCustomers(),
      api.getSamples(),
      api.getSettings(),
    ]);
    chatState.customers = customers || [];
    chatState.samples = samples || [];
    chatState.settings = settings;
    renderSamples();
  } catch {
    // Keep UI functional even if initial fetch fails
  }
  applyLabels();
}

init();
