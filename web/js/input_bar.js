import { t } from "./i18n.js";
import { createSpeechController, isSpeechRecognitionSupported } from "./voice.js";

export function mountInputBar(
  container,
  { onSubmit, placeholderKey = "input_placeholder", initialText = "" } = {}
) {
  if (!container) return null;

  let micState = "idle";
  let lastInputType = "text";
  let busy = false;

  container.innerHTML = `
    <div class="input-bar-wrap">
      <div class="input-bar-status-row">
        <span class="input-live-status muted" aria-live="polite" data-role="status"></span>
      </div>
      <div class="input-bar-row">
        <div class="input-shell" data-role="shell">
          <textarea
            class="input-textarea"
            rows="1"
            data-role="textarea"
            placeholder="${t(placeholderKey)}"
            aria-label="${t(placeholderKey)}"
          ></textarea>
          <button
            type="button"
            class="btn btn-primary input-send-btn"
            data-role="send"
            aria-label="${t("send")}"
            disabled
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <line x1="5" y1="12" x2="19" y2="12"></line>
              <polyline points="12 5 19 12 12 19"></polyline>
            </svg>
          </button>
        </div>
        <button
          type="button"
          class="btn btn-primary input-mic-btn"
          data-role="mic"
          aria-pressed="false"
          aria-label="${t("mic_start")}"
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="9" y="2" width="6" height="12" rx="3"></rect>
            <path d="M5 10a7 7 0 0 0 14 0"></path>
            <line x1="12" y1="17" x2="12" y2="22"></line>
          </svg>
        </button>
      </div>
    </div>
  `;

  const textarea = container.querySelector('[data-role="textarea"]');
  const sendBtn = container.querySelector('[data-role="send"]');
  const micBtn = container.querySelector('[data-role="mic"]');
  const statusEl = container.querySelector('[data-role="status"]');

  if (initialText) {
    textarea.value = initialText;
  }

  function autoResize() {
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 120)}px`;
  }

  function syncButtons() {
    const hasText = Boolean(textarea.value.trim());
    sendBtn.disabled = busy || !hasText;
    micBtn.disabled = busy;
    micBtn.setAttribute("aria-pressed", String(micState === "listening"));
    micBtn.classList.toggle("is-listening", micState === "listening");
    micBtn.setAttribute(
      "aria-label",
      micState === "listening" ? t("mic_stop") : t("mic_start")
    );
  }

  function setStatus(text) {
    statusEl.textContent = text || "";
  }

  const speech = createSpeechController({
    onState(next) {
      micState = next;
      if (next === "listening") {
        setStatus(t("listening"));
      } else if (next === "idle" && statusEl.textContent === t("listening")) {
        setStatus("");
      }
      syncButtons();
    },
    onTranscript(text, isFinal) {
      lastInputType = "voice";
      textarea.value = text;
      autoResize();
      syncButtons();
      setStatus(isFinal ? text : `${t("listening")} ${text}`);
    },
    onError() {
      micState = "error";
      setStatus(t("mic_unavailable"));
      syncButtons();
    },
  });

  async function submitCurrent() {
    const text = textarea.value.trim();
    if (!text || busy || typeof onSubmit !== "function") return;
    if (speech.isActive()) speech.stop();

    busy = true;
    const mode = lastInputType;
    setStatus(t("processing"));
    syncButtons();

    try {
      await onSubmit(text, mode);
      textarea.value = "";
      lastInputType = "text";
      autoResize();
      setStatus("");
    } catch (err) {
      setStatus((err && err.message) || t("error_generic"));
    } finally {
      busy = false;
      syncButtons();
      textarea.focus();
    }
  }

  textarea.addEventListener("input", () => {
    if (!speech.isActive()) {
      lastInputType = "text";
    }
    autoResize();
    syncButtons();
  });

  textarea.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitCurrent();
    }
  });

  sendBtn.addEventListener("click", submitCurrent);

  micBtn.addEventListener("click", () => {
    if (!isSpeechRecognitionSupported()) {
      micState = "error";
      setStatus(t("mic_unavailable"));
      syncButtons();
      textarea.focus();
      return;
    }
    if (speech.isActive()) {
      speech.stop();
    } else {
      speech.start();
    }
  });

  function updateLanguage() {
    textarea.placeholder = t(placeholderKey);
    textarea.setAttribute("aria-label", t(placeholderKey));
    sendBtn.setAttribute("aria-label", t("send"));
    if (micState === "listening") setStatus(t("listening"));
    if (micState === "error") setStatus(t("mic_unavailable"));
    syncButtons();
  }

  function setDraft(text, inputType = "text") {
    textarea.value = text;
    lastInputType = inputType;
    autoResize();
    syncButtons();
    textarea.focus();
  }

  autoResize();
  syncButtons();

  return {
    updateLanguage,
    setDraft,
    destroy: () => speech.stop(),
  };
}
