import { getLang } from "./i18n.js";

export function isSpeechRecognitionSupported() {
  return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
}

export function isSpeechSynthesisSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined";
}

export function stopSpeaking() {
  if (isSpeechSynthesisSupported()) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // Ignore synthesis cancel errors
    }
  }
}

export function speakReply(text, { lang = getLang(), enabled = true } = {}) {
  if (!enabled || !text || !isSpeechSynthesisSupported()) return false;
  try {
    const targetLang = lang === "hi" ? "hi-IN" : "en-IN";
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(String(text));
    utter.lang = targetLang;
    const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
    const match =
      voices.find((v) => v.lang && v.lang.toLowerCase() === targetLang.toLowerCase()) ||
      voices.find((v) => v.lang && v.lang.toLowerCase().startsWith(lang === "hi" ? "hi" : "en"));
    if (match) utter.voice = match;
    window.speechSynthesis.speak(utter);
    return true;
  } catch {
    return false;
  }
}

export function createSpeechController({
  onState = () => {},
  onTranscript = () => {},
  onError = () => {},
} = {}) {
  let recognition = null;
  let active = false;

  function stop() {
    active = false;
    if (recognition) {
      try {
        recognition.stop();
      } catch {
        // Ignore stop errors when already idle
      }
    }
  }

  function start() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      onState("error");
      onError("unsupported");
      return false;
    }

    if (active) {
      stop();
      return false;
    }

    recognition = new SpeechRec();
    recognition.lang = getLang() === "hi" ? "hi-IN" : "en-IN";
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    recognition.continuous = false;

    active = true;
    onState("listening");

    recognition.onresult = (event) => {
      let interim = "";
      let finalText = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const res = event.results[i];
        const txt = (res[0] && res[0].transcript) || "";
        if (res.isFinal) {
          finalText += txt;
        } else {
          interim += txt;
        }
      }
      if (interim) onTranscript(interim.trim(), false);
      if (finalText) onTranscript(finalText.trim(), true);
    };

    recognition.onerror = (event) => {
      active = false;
      onState("error");
      onError((event && event.error) || "speech-error");
    };

    recognition.onend = () => {
      const wasActive = active;
      active = false;
      if (wasActive) {
        onState("idle");
      }
    };

    try {
      recognition.start();
      return true;
    } catch {
      active = false;
      onState("error");
      onError("start-failed");
      return false;
    }
  }

  return {
    start,
    stop,
    isActive: () => active,
  };
}
