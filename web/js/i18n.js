import { TAGLINE_EN, TAGLINE_HI } from "./brand.js";

export const STRINGS = {
  tagline: { en: TAGLINE_EN, hi: TAGLINE_HI },
  skip_to_content: { en: "Skip to content", hi: "मुख्य सामग्री पर जाएँ" },
  nav_home: { en: "Home", hi: "होम" },
  nav_inbox: { en: "Inbox", hi: "इनबॉक्स" },
  nav_to_collect: { en: "To Collect", hi: "कुल बकाया" },
  nav_customers: { en: "Customers", hi: "ग्राहक" },
  nav_more: { en: "More", hi: "और" },
  nav_approvals: { en: "Pending Approvals", hi: "मंज़ूरी बाकी" },
  nav_packing: { en: "Packing List", hi: "पैकिंग लिस्ट" },
  nav_trace: { en: "Agent Trace", hi: "एजेंट ट्रेस" },
  nav_settings: { en: "Settings", hi: "सेटिंग्स" },
  nav_customer_chat: { en: "Customer Chat", hi: "ग्राहक चैट" },
  to_collect: { en: "To Collect", hi: "कुल बकाया" },
  got_payment: { en: "Got Payment", hi: "पैसे मिले" },
  remind: { en: "Remind", hi: "रिमाइंडर भेजें" },
  needs_review: { en: "Needs Review", hi: "जाँच बाकी" },
  save: { en: "Save", hi: "सेव करें" },
  approve: { en: "Approve", hi: "मंज़ूर करें" },
  edit: { en: "Edit", hi: "बदलें" },
  reject: { en: "Cancel", hi: "रद्द करें" },
  close: { en: "Close", hi: "बंद करें" },
  send: { en: "Send", hi: "भेजें" },
  listening: { en: "Listening…", hi: "सुन रहा हूँ…" },
  processing: { en: "Understanding…", hi: "समझ रहा हूँ…" },
  mic_start: { en: "Start voice input", hi: "बोलकर लिखें" },
  mic_stop: { en: "Stop voice input", hi: "सुनना बंद करें" },
  mic_unavailable: {
    en: "Mic not available in this browser — type below anytime.",
    hi: "इस ब्राउज़र में माइक नहीं चल रहा — नीचे टाइप करें।",
  },
  input_placeholder: {
    en: "Speak or type order / payment…",
    hi: "ऑर्डर या हिसाब बोलें या लिखें…",
  },
  simulated_whatsapp: { en: "Simulated WhatsApp", hi: "सिमुलेटेड व्हाट्सऐप" },
  simulated_label: { en: "Simulated", hi: "सिमुलेटेड" },
  opened_not_delivered: {
    en: "Opened in app, not delivered",
    hi: "ऐप में खुला, डिलीवर नहीं हुआ",
  },
  overdue_days: { en: "Overdue {days} days", hi: "{days} दिन बकाया" },
  auto_set: { en: "Auto-set by agent", hi: "एजेंट ने तय किया" },
  today_orders: { en: "Today's Orders", hi: "आज के ऑर्डर" },
  pending_approvals_title: { en: "Pending Approvals", hi: "मंज़ूरी बाकी" },
  queued_offline_title: { en: "Offline Queue", hi: "ऑफ़लाइन कतार" },
  flush_queue: { en: "Process Queue Now", hi: "कतार अभी चलाएँ" },
  guided_entry: { en: "Guided Entry", hi: "आसान एंट्री" },
  no_pending_balances: { en: "No pending balances", hi: "कोई बकाया नहीं है" },
  no_pending_orders: { en: "No orders waiting for approval", hi: "कोई ऑर्डर मंज़ूरी के लिए बाकी नहीं" },
  no_inbox_messages: { en: "No customer messages yet", hi: "अभी कोई ग्राहक संदेश नहीं" },
  no_packing_items: { en: "Nothing to pack right now", hi: "अभी पैकिंग के लिए कुछ नहीं" },
  no_trace_yet: { en: "Send a message to inspect the agent steps", hi: "एजेंट के स्टेप देखने के लिए एक संदेश भेजें" },
  model_loading: { en: "Model loading…", hi: "मॉडल लोड हो रहा है…" },
  key_not_set: { en: "Key not set", hi: "की सेट नहीं है" },
  model_ready: { en: "Assistant ready", hi: "असिस्टेंट तैयार है" },
  offline_queued_notice: {
    en: "Assistant offline — saved to queue and will move to Pending Approvals once ready.",
    hi: "असिस्टेंट ऑफ़लाइन है — संदेश सेव हो गया है, तैयार होते ही मंज़ूरी बाकी में आएगा।",
  },
  shop_name_label: { en: "Shop Name", hi: "दुकान का नाम" },
  always_speak_label: { en: "Always read replies aloud", hi: "हमेशा जवाब बोलकर सुनाएँ" },
  reminder_days_label: { en: "Default due days", hi: "बकाया दिन (डिफ़ॉल्ट)" },
  saved_ok: { en: "Saved", hi: "सेव हो गया" },
  loading: { en: "Loading…", hi: "लोड हो रहा है…" },
  error_generic: { en: "Something went wrong. Please retry.", hi: "कुछ गड़बड़ हुई। फिर से कोशिश करें।" },
  open_customer_chat: { en: "Open Customer Chat", hi: "ग्राहक चैट खोलें" },
  toggle_lang_label: { en: "Switch to Hindi", hi: "अंग्रेज़ी में बदलें" },
  counter_mode_title: { en: "Counter Billing", hi: "काउंटर हिसाब" },
  counter_hint: {
    en: "Speak or type an order, payment, or udhaar entry below.",
    hi: "नीचे बोलकर या लिखकर ऑर्डर, पैसे या उधार दर्ज करें।",
  },
  draft_ready: { en: "Draft Ready", hi: "ड्राफ्ट तैयार" },
  walk_in_customer: { en: "Walk-in Customer", hi: "नकद ग्राहक" },
  total_label: { en: "Total", hi: "कुल रकम" },
  customer_label: { en: "Customer", hi: "ग्राहक" },
  item_label: { en: "Item", hi: "सामान" },
  quantity_label: { en: "Quantity", hi: "मात्रा" },
  payment_label: { en: "Cash / UPI Paid", hi: "नकद / यूपीआई मिला" },
  mark_udhaar: { en: "Add remaining to udhaar", hi: "बाकी रकम उधार में जोड़ें" },
  owner_app: { en: "Owner App", hi: "दुकान ऐप" },
  chat_customer_picker: { en: "Customer", hi: "ग्राहक" },
  auto_detect_customer: { en: "Auto-detect from message", hi: "संदेश से पहचानें" },
  record_note: { en: "Record Voice Note", hi: "वॉइस नोट रिकॉर्ड करें" },
  stop_recording: { en: "Stop Recording", hi: "रिकॉर्डिंग रोकें" },
  upload_audio: { en: "Upload Audio", hi: "ऑडियो अपलोड करें" },
  recording_now: { en: "Recording…", hi: "रिकॉर्ड हो रहा है…" },
  recorder_unavailable: {
    en: "Audio recording is unavailable here — upload a file or type below.",
    hi: "यहाँ रिकॉर्डिंग उपलब्ध नहीं है — फ़ाइल अपलोड करें या नीचे टाइप करें।",
  },
  play_voice_note: { en: "Play voice note", hi: "वॉइस नोट चलाएँ" },
  pause_voice_note: { en: "Pause voice note", hi: "वॉइस नोट रोकें" },
  sample_notes_title: { en: "Try a sample message", hi: "सैंपल संदेश आज़माएँ" },
  voice_channel: { en: "Voice Note", hi: "वॉइस नोट" },
  text_channel: { en: "Typed Message", hi: "लिखा संदेश" },
  shop_greeting: {
    en: "Namaste! Speak, record a voice note, or type your kirana order below.",
    hi: "नमस्ते! नीचे बोलकर, वॉइस नोट भेजकर या लिखकर अपना राशन ऑर्डर बताएँ।",
  },
  approved_label: { en: "Approved", hi: "मंज़ूर" },
  rejected_label: { en: "Cancelled", hi: "रद्द" },
  voice_approve_hint: {
    en: "Tap Approve, or speak / type 'haan' to approve.",
    hi: "मंज़ूर दबाएँ, या 'हाँ' बोलकर या लिखकर मंज़ूर करें।",
  },
  save_and_approve: { en: "Save & Approve", hi: "सेव और मंज़ूर करें" },
  copy_draft: { en: "Copy Confirmation", hi: "संदेश कॉपी करें" },
  copied_ok: { en: "Copied", hi: "कॉपी हो गया" },
  confirm_cancel_title: { en: "Cancel this order?", hi: "यह ऑर्डर रद्द करें?" },
  confirm_cancel_body: {
    en: "Cancelled orders are not added to the customer's ledger.",
    hi: "रद्द किए गए ऑर्डर ग्राहक के खाते में नहीं जुड़ेंगे।",
  },
  source_counter_voice: { en: "Counter Voice", hi: "काउंटर आवाज़" },
  source_counter_text: { en: "Counter Text", hi: "काउंटर टाइप" },
  source_customer_voice: { en: "WhatsApp Voice (Sim)", hi: "व्हाट्सऐप वॉइस (सिम)" },
  source_customer_text: { en: "WhatsApp Text (Sim)", hi: "व्हाट्सऐप टेक्स्ट (सिम)" },
  clarify_step: { en: "Question {n} of 2", hi: "सवाल {n} / 2" },
  clarify_placeholder: {
    en: "Tap an option, or speak / type your answer…",
    hi: "विकल्प चुनें, या जवाब बोलें या लिखें…",
  },
  clarify_handed_owner: {
    en: "Handed to owner after 2 questions.",
    hi: "2 सवालों के बाद मालिक के पास भेजा गया।",
  },
  listen_reply: { en: "Read aloud", hi: "सुनें" },
  search_customers: { en: "Search customers…", hi: "ग्राहक खोजें…" },
  add_customer: { en: "Add Customer", hi: "नया ग्राहक जोड़ें" },
  view_ledger: { en: "View Ledger", hi: "खाता देखें" },
  all_ledger: { en: "All Ledger", hi: "पूरा खाता" },
  back_to_customers: { en: "Back to Customers", hi: "ग्राहकों पर लौटें" },
  settled_label: { en: "Settled", hi: "हिसाब साफ़" },
  credit_limit_label: { en: "Limit", hi: "लिमिट" },
  date_col: { en: "Date", hi: "तारीख़" },
  type_col: { en: "Type", hi: "प्रकार" },
  note_col: { en: "Note", hi: "विवरण" },
  amount_col: { en: "Amount", hi: "रकम" },
  entry_udhaar: { en: "Udhaar", hi: "उधार" },
  entry_payment: { en: "Payment", hi: "जमा" },
  entry_cash: { en: "Cash", hi: "नकद" },
  phone_label: { en: "Phone", hi: "फ़ोन" },
  locality_label: { en: "Locality", hi: "इलाका" },
  packing_summary: { en: "Items to Pack", hi: "पैक करने का सामान" },
  start_packing: { en: "Start Packing", hi: "पैकिंग शुरू करें" },
  mark_done: { en: "Mark Done", hi: "तैयार है" },
  packing_status_approved: { en: "To Pack", hi: "पैक बाकी" },
  packing_status_packing: { en: "Packing", hi: "पैक हो रहा" },
  packing_status_done: { en: "Packed", hi: "तैयार" },
  raw_input_label: { en: "Raw Input", hi: "मूल संदेश" },
  normalized_label: { en: "Normalised", hi: "साफ़ रूप" },
  show_trace: { en: "Show Steps", hi: "स्टेप देखें" },
  hide_trace: { en: "Hide Steps", hi: "स्टेप छुपाएँ" },
};

const STORAGE_KEY = "dukaan_lang";
const inrFormatter = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

let currentLang = loadInitialLang();

function loadInitialLang() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "hi" || saved === "en") return saved;
  } catch {
    // Ignore storage restriction
  }
  return "en";
}

export function getLang() {
  return currentLang;
}

export function setLang(lang) {
  currentLang = lang === "hi" ? "hi" : "en";
  document.documentElement.lang = currentLang;
  try {
    localStorage.setItem(STORAGE_KEY, currentLang);
  } catch {
    // Ignore storage restriction
  }
  window.dispatchEvent(new CustomEvent("dukaan:langchange", { detail: { lang: currentLang } }));
  return currentLang;
}

export function toggleLang() {
  return setLang(currentLang === "en" ? "hi" : "en");
}

export function t(key, vars = {}) {
  const entry = STRINGS[key];
  let text = entry ? entry[currentLang] || entry.en : key;
  for (const [k, v] of Object.entries(vars)) {
    text = text.replaceAll(`{${k}}`, String(v));
  }
  return text;
}

export function formatINR(amount) {
  const num = Number(amount || 0);
  return `₹${inrFormatter.format(Number.isFinite(num) ? num : 0)}`;
}

export function formatNum(value) {
  const num = Number(value || 0);
  return inrFormatter.format(Number.isFinite(num) ? num : 0);
}
