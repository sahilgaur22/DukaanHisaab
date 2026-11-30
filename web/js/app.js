import { api } from "./api.js";
import { BRAND_NAME, LOGO_SRC } from "./brand.js";
import { formatNum, getLang, setLang, t, toggleLang } from "./i18n.js";
import { mountInputBar } from "./input_bar.js";
import { iconSvg, NAV_ITEMS } from "./nav.js";
import { speakReply } from "./voice.js";
import { renderApprovalsView } from "./views/approvals.js";
import { renderCounterHome, renderGuidedModalBody } from "./views/counter.js";
import { renderCustomersView, renderNewCustomerModal } from "./views/customers.js";
import { renderInboxView } from "./views/inbox.js";
import {
  detectApprovalCommand,
  escapeHtml,
  renderEditOrderModal,
} from "./views/order_card.js";
import { renderPackingView } from "./views/packing.js";
import { renderTraceView } from "./views/trace.js";

const state = {
  route: "home",
  health: null,
  settings: null,
  customers: [],
  orders: [],
  inbox: { pending_count: 0, orders: [], queued: [] },
  queue: [],
  samples: [],
  lastCounterResponse: null,
  lastApproval: null,
  lastMoreTrigger: null,
  customerSearch: "",
  selectedCustomerDetail: null,
  showAllLedger: false,
  allLedger: [],
  expandedTraceIds: new Set(),
};

let counterInputBar = null;

const els = {
  mobileBrandName: document.getElementById("mobile-brand-name"),
  mobileTagline: document.getElementById("mobile-tagline"),
  mobileLogo: document.getElementById("mobile-logo"),
  sideBrandName: document.getElementById("side-brand-name"),
  sideTagline: document.getElementById("side-tagline"),
  sideLogo: document.getElementById("side-logo"),
  skipLink: document.getElementById("skip-link"),
  mobileLangBtn: document.getElementById("mobile-lang-toggle"),
  sideLangBtn: document.getElementById("side-lang-toggle"),
  sideList: document.getElementById("side-nav-list"),
  sideBottom: document.getElementById("side-nav-bottom"),
  bottomNav: document.getElementById("bottom-nav"),
  viewRoot: document.getElementById("view-root"),
  inputDock: document.getElementById("input-dock"),
  sheetBackdrop: document.getElementById("more-sheet-backdrop"),
  sheetTitle: document.getElementById("more-sheet-title"),
  sheetList: document.getElementById("more-sheet-list"),
  sheetClose: document.getElementById("more-sheet-close"),
  guidedBackdrop: document.getElementById("guided-sheet-backdrop"),
  guidedTitle: document.getElementById("guided-sheet-title"),
  guidedBody: document.getElementById("guided-sheet-body"),
  guidedClose: document.getElementById("guided-sheet-close"),
};

function applyBrand() {
  document.title = BRAND_NAME;
  for (const el of [els.mobileBrandName, els.sideBrandName]) {
    if (el) el.textContent = BRAND_NAME;
  }
  for (const el of [els.mobileTagline, els.sideTagline]) {
    if (el) el.textContent = t("tagline");
  }
  for (const img of [els.mobileLogo, els.sideLogo]) {
    if (img && LOGO_SRC) {
      img.src = LOGO_SRC;
      img.alt = `${BRAND_NAME} logo`;
      img.hidden = false;
    }
  }
  if (els.skipLink) {
    els.skipLink.textContent = t("skip_to_content");
  }
}

function getBadgeCount(item) {
  if (item.id === "inbox") return state.inbox.pending_count || 0;
  if (item.id === "approvals") {
    return state.orders.filter(
      (o) => o.status === "pending_approval" || o.status === "pending_clarification"
    ).length;
  }
  return 0;
}

function renderLangButtons() {
  const lang = getLang();
  const text = lang === "en" ? "EN | हिं" : "हिं | EN";
  for (const btn of [els.mobileLangBtn, els.sideLangBtn]) {
    if (!btn) continue;
    btn.textContent = text;
    btn.setAttribute("aria-pressed", String(lang === "hi"));
    btn.setAttribute("aria-label", t("toggle_lang_label"));
  }
}

function renderNav() {
  els.sideList.innerHTML = "";
  els.sideBottom.innerHTML = "";

  for (const item of NAV_ITEMS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "side-item";
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", String(state.route === item.id));
    btn.setAttribute("aria-label", t(item.labelKey));
    btn.setAttribute("title", t(item.labelKey));
    const count = getBadgeCount(item);
    const badgeHtml = count > 0 ? `<span class="nav-badge tabular-nums">${formatNum(count)}</span>` : "";
    btn.innerHTML = `${iconSvg(item.icon)}<span class="nav-label">${t(item.labelKey)}</span>${badgeHtml}`;
    btn.addEventListener("click", () => navigate(item.id));
    if (item.bottomGroup) {
      els.sideBottom.appendChild(btn);
    } else {
      els.sideList.appendChild(btn);
    }
  }

  els.bottomNav.innerHTML = "";
  const primary = NAV_ITEMS.filter((i) => i.mobilePrimary);
  const moreSelected = !primary.some((i) => i.id === state.route);

  for (const item of primary) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "bottom-tab";
    btn.setAttribute("role", "tab");
    btn.setAttribute("aria-selected", String(state.route === item.id));
    btn.setAttribute("aria-label", t(item.labelKey));
    const count = getBadgeCount(item);
    const badgeHtml = count > 0 ? `<span class="nav-badge tabular-nums">${formatNum(count)}</span>` : "";
    btn.innerHTML = `<span class="nav-icon-wrap">${iconSvg(item.icon)}${badgeHtml}</span><span class="nav-label">${t(item.labelKey)}</span>`;
    btn.addEventListener("click", () => navigate(item.id));
    els.bottomNav.appendChild(btn);
  }

  const moreBtn = document.createElement("button");
  moreBtn.type = "button";
  moreBtn.className = "bottom-tab";
  moreBtn.setAttribute("role", "tab");
  moreBtn.setAttribute("aria-selected", String(moreSelected));
  moreBtn.setAttribute("aria-haspopup", "dialog");
  moreBtn.setAttribute("aria-label", t("nav_more"));
  moreBtn.innerHTML = `<span class="nav-icon-wrap">${iconSvg("more")}</span><span class="nav-label">${t("nav_more")}</span>`;
  moreBtn.addEventListener("click", () => openMoreSheet(moreBtn));
  els.bottomNav.appendChild(moreBtn);
}

function openMoreSheet(trigger) {
  state.lastMoreTrigger = trigger;
  els.sheetTitle.textContent = t("nav_more");
  els.sheetClose.setAttribute("aria-label", t("close"));
  els.sheetList.innerHTML = "";

  const secondary = NAV_ITEMS.filter((i) => !i.mobilePrimary);
  for (const item of secondary) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sheet-item";
    if (state.route === item.id) btn.setAttribute("aria-current", "page");
    const count = getBadgeCount(item);
    const countHtml = count > 0 ? `<span class="pill pill-pend tabular-nums">${formatNum(count)}</span>` : "";
    btn.innerHTML = `<span style="display:flex;align-items:center;gap:10px;">${iconSvg(item.icon)}<span>${t(item.labelKey)}</span></span>${countHtml}`;
    btn.addEventListener("click", () => {
      closeMoreSheet();
      navigate(item.id);
    });
    els.sheetList.appendChild(btn);
  }

  els.sheetBackdrop.hidden = false;
  const firstBtn = els.sheetList.querySelector("button");
  if (firstBtn) firstBtn.focus();
}

function closeMoreSheet() {
  if (els.sheetBackdrop.hidden) return;
  els.sheetBackdrop.hidden = true;
  if (state.lastMoreTrigger && typeof state.lastMoreTrigger.focus === "function") {
    state.lastMoreTrigger.focus();
  }
}

function closeModalSheet() {
  els.guidedBackdrop.hidden = true;
}

async function openGuidedSheet() {
  els.guidedTitle.textContent = t("guided_entry");
  els.guidedClose.setAttribute("aria-label", t("close"));
  els.guidedBody.innerHTML = `<p class="muted">${t("loading")}</p>`;
  els.guidedBackdrop.hidden = false;

  try {
    const options = await api.getGuidedOptions();
    els.guidedBody.innerHTML = renderGuidedModalBody(options);
    const form = document.getElementById("guided-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const customerId = document.getElementById("guided-customer").value || null;
      const itemId = document.getElementById("guided-item").value || null;
      const qty = Number(document.getElementById("guided-qty").value || 1);
      const payment = Number(document.getElementById("guided-payment").value || 0);
      const isUdhaar = document.getElementById("guided-udhaar").checked;
      const errEl = document.getElementById("guided-err");

      try {
        const res = await api.createGuidedOrder({
          customer_id: customerId,
          items: itemId ? [{ item_id: itemId, quantity: qty }] : [],
          payment_amount: payment,
          is_udhaar: isUdhaar,
          channel: "counter",
          input_type: "text",
        });
        state.lastCounterResponse = res;
        closeModalSheet();
        await refreshData();
      } catch (err) {
        errEl.textContent = err.message || t("error_generic");
      }
    });
  } catch (err) {
    els.guidedBody.innerHTML = `<p class="muted">${escapeHtml(err.message || t("error_generic"))}</p>`;
  }
}

function findOrderById(orderId) {
  if (state.lastCounterResponse && state.lastCounterResponse.order && state.lastCounterResponse.order.id === orderId) {
    return state.lastCounterResponse.order;
  }
  return state.orders.find((o) => o.id === orderId) || null;
}

function openEditOrderSheet(orderId) {
  const order = findOrderById(orderId);
  if (!order) return;
  els.guidedTitle.textContent = t("edit");
  els.guidedClose.setAttribute("aria-label", t("close"));
  els.guidedBody.innerHTML = renderEditOrderModal(order, state.customers);
  els.guidedBackdrop.hidden = false;

  const form = document.getElementById("edit-order-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const customerId = document.getElementById("edit-order-customer").value || null;
    const paymentReceived = Number(document.getElementById("edit-order-payment").value || 0);
    const isUdhaar = document.getElementById("edit-order-udhaar").checked;
    const errEl = document.getElementById("edit-order-err");

    const editedItems = (order.items || []).map((it, idx) => {
      const qtyInput = document.getElementById(`edit-qty-${idx}`);
      const quantity = qtyInput ? Number(qtyInput.value || it.quantity) : it.quantity;
      return {
        item_id: it.item_id,
        name: it.name,
        quantity,
        unit: it.unit,
      };
    });

    try {
      await handleApproveOrder(order.id, {
        customer_id: customerId,
        items: editedItems,
        payment_received: paymentReceived,
        is_udhaar: isUdhaar,
      });
      closeModalSheet();
    } catch (err) {
      errEl.textContent = err.message || t("error_generic");
    }
  });
}

function openConfirmRejectSheet(orderId) {
  els.guidedTitle.textContent = t("confirm_cancel_title");
  els.guidedClose.setAttribute("aria-label", t("close"));
  els.guidedBody.innerHTML = `
    <p class="muted">${t("confirm_cancel_body")}</p>
    <div class="actions-row" style="margin-top:16px;">
      <button id="confirm-reject-btn" type="button" class="btn btn-primary">${t("reject")}</button>
      <button id="abort-reject-btn" type="button" class="btn btn-secondary">${t("close")}</button>
    </div>
  `;
  els.guidedBackdrop.hidden = false;

  document.getElementById("abort-reject-btn").addEventListener("click", closeModalSheet);
  document.getElementById("confirm-reject-btn").addEventListener("click", async () => {
    await api.rejectOrder(orderId);
    if (state.lastCounterResponse && state.lastCounterResponse.order && state.lastCounterResponse.order.id === orderId) {
      state.lastCounterResponse = null;
    }
    closeModalSheet();
    await refreshData();
  });
}

async function handleApproveOrder(orderId, payload = {}) {
  const result = await api.approveOrder(orderId, payload);
  state.lastApproval = result;
  if (state.lastCounterResponse && state.lastCounterResponse.order && state.lastCounterResponse.order.id === orderId) {
    state.lastCounterResponse = null;
  }
  const alwaysSpeak = Boolean(state.settings && state.settings.always_speak);
  if (payload.approved_by_voice || alwaysSpeak) {
    const lang = getLang();
    const draft = result.confirmation_draft && (lang === "hi" ? result.confirmation_draft.hi : result.confirmation_draft.en);
    speakReply(draft, { lang, enabled: true });
  }
  await refreshData();
}

async function handleClarifyOrder(orderId, answer, inputType = "text") {
  const res = await api.clarifyOrder(orderId, answer, inputType);
  if (state.lastCounterResponse && state.lastCounterResponse.order && state.lastCounterResponse.order.id === orderId) {
    state.lastCounterResponse = res;
  }
  if (res.should_speak) {
    const lang = getLang();
    speakReply(lang === "hi" ? res.reply_hi : res.reply_en, { lang, enabled: true });
  }
  await refreshData();
}

async function handleCopyDraft(text, btn) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    }
    btn.textContent = t("copied_ok");
  } catch {
    btn.textContent = t("copied_ok");
  }
}

function openNewCustomerSheet() {
  els.guidedTitle.textContent = t("add_customer");
  els.guidedClose.setAttribute("aria-label", t("close"));
  els.guidedBody.innerHTML = renderNewCustomerModal();
  els.guidedBackdrop.hidden = false;

  const form = document.getElementById("new-customer-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = document.getElementById("new-cust-name").value.trim();
    const phone = document.getElementById("new-cust-phone").value.trim();
    const locality = document.getElementById("new-cust-locality").value.trim();
    const errEl = document.getElementById("new-cust-err");
    try {
      await api.createCustomer({ name, phone, locality });
      closeModalSheet();
      await refreshData();
    } catch (err) {
      errEl.textContent = err.message || t("error_generic");
    }
  });
}

function llmStatusPill() {
  if (!state.health) {
    return `<span class="pill pill-info"><span aria-hidden="true">…</span><span>${t("loading")}</span></span>`;
  }
  const st = state.health.model_status;
  if (st === "ready") {
    return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("model_ready")} (${state.health.llm_provider})</span></span>`;
  }
  if (st === "key not set") {
    return `<span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("key_not_set")}</span></span>`;
  }
  return `<span class="pill pill-info"><span aria-hidden="true">●</span><span>${t("model_loading")}</span></span>`;
}

function renderSettingsView() {
  const s = state.settings || {};
  return `
    <div class="view-head">
      <h2 class="view-title">${t("nav_settings")}</h2>
    </div>
    <section class="card">
      <form id="settings-form" class="form-stack">
        <div class="field-group">
          <label class="field-label" for="setting-shop-name">${t("shop_name_label")}</label>
          <input id="setting-shop-name" class="input-field" type="text" value="${escapeHtml(s.shop_name || BRAND_NAME)}" required>
        </div>
        <div class="field-group">
          <label class="field-label" for="setting-due-days">${t("reminder_days_label")}</label>
          <input id="setting-due-days" class="input-field tabular-nums" type="number" min="1" max="90" value="${Number(s.default_reschedule_days || 30)}">
        </div>
        <label class="checkbox-row">
          <input id="setting-always-speak" type="checkbox" ${s.always_speak ? "checked" : ""}>
          <span>${t("always_speak_label")}</span>
        </label>
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
          <button class="btn btn-primary" type="submit">${t("save")}</button>
          <span id="settings-save-msg" class="muted" role="status" aria-live="polite"></span>
        </div>
      </form>
    </section>
  `;
}

function renderPlaceholderView(titleKey, emptyKey) {
  return `
    <div class="view-head">
      <h2 class="view-title">${t(titleKey)}</h2>
      ${llmStatusPill()}
    </div>
    <section class="card">
      <p class="muted">${t(emptyKey)}</p>
    </section>
  `;
}

function activePendingOrderForCommand() {
  if (
    state.route === "home" &&
    state.lastCounterResponse &&
    state.lastCounterResponse.order &&
    state.lastCounterResponse.order.status === "pending_approval"
  ) {
    return state.lastCounterResponse.order;
  }
  return state.orders.find((o) => o.status === "pending_approval") || null;
}

function syncInputDock() {
  if (state.route === "home" || state.route === "approvals") {
    els.inputDock.hidden = false;
    if (!counterInputBar) {
      counterInputBar = mountInputBar(els.inputDock, {
        onSubmit: async (text, inputType) => {
          const cmd = detectApprovalCommand(text);
          const target = activePendingOrderForCommand();
          if (cmd === "approve" && target) {
            await handleApproveOrder(target.id, { approved_by_voice: inputType === "voice" });
            return;
          }
          if (cmd === "reject" && target) {
            openConfirmRejectSheet(target.id);
            return;
          }
          const res = await api.sendMessage({
            text,
            channel: "counter",
            input_type: inputType,
          });
          state.lastCounterResponse = res;
          if (res.should_speak) {
            const lang = getLang();
            speakReply(lang === "hi" ? res.reply_hi : res.reply_en, { lang, enabled: true });
          }
          await refreshData();
        },
      });
    } else {
      counterInputBar.updateLanguage();
    }
  } else {
    els.inputDock.hidden = true;
  }
}

function renderMain() {
  if (state.route === "home") {
    const view = renderCounterHome({
      state,
      llmStatusPill,
      onSelectSample: (txt) => {
        if (counterInputBar) counterInputBar.setDraft(txt, "text");
      },
      onOpenGuided: openGuidedSheet,
      onApproveOrder: (id) => handleApproveOrder(id, {}),
      onEditOrder: openEditOrderSheet,
      onRejectOrder: openConfirmRejectSheet,
      onClarifyOrder: handleClarifyOrder,
      onCopyDraft: handleCopyDraft,
      onFlushQueue: async () => {
        await api.flushQueue();
        await refreshData();
      },
    });
    els.viewRoot.innerHTML = view.html;
    view.bind(els.viewRoot);
    syncInputDock();
    return;
  }

  if (state.route === "inbox") {
    const view = renderInboxView({
      inbox: state.inbox,
      onApprove: (id) => handleApproveOrder(id, {}),
      onEdit: openEditOrderSheet,
      onReject: openConfirmRejectSheet,
      onClarify: handleClarifyOrder,
      onFlushQueue: async () => {
        await api.flushQueue();
        await refreshData();
      },
    });
    els.viewRoot.innerHTML = view.html;
    view.bind(els.viewRoot);
    syncInputDock();
    return;
  }

  if (state.route === "approvals") {
    const view = renderApprovalsView({
      orders: state.orders,
      queue: state.queue,
      lastApproval: state.lastApproval,
      onApprove: (id) => handleApproveOrder(id, {}),
      onEdit: openEditOrderSheet,
      onReject: openConfirmRejectSheet,
      onClarify: handleClarifyOrder,
      onCopyDraft: handleCopyDraft,
      onFlushQueue: async () => {
        await api.flushQueue();
        await refreshData();
      },
    });
    els.viewRoot.innerHTML = view.html;
    view.bind(els.viewRoot);
    syncInputDock();
    return;
  }

  if (state.route === "customers" || state.route === "tocollect") {
    const view = renderCustomersView({
      customers: state.customers,
      selectedDetail: state.selectedCustomerDetail,
      showAllLedger: state.showAllLedger,
      allLedger: state.allLedger,
      searchQuery: state.customerSearch,
      onlyWithBalance: state.route === "tocollect",
      onSearch: (q) => {
        state.customerSearch = q;
        renderMain();
        const inp = document.getElementById("customer-search-input");
        if (inp) {
          inp.focus();
          inp.setSelectionRange(q.length, q.length);
        }
      },
      onSelectCustomer: async (cid) => {
        state.selectedCustomerDetail = await api.getCustomerDetail(cid);
        state.showAllLedger = false;
        renderMain();
      },
      onBackToList: () => {
        state.selectedCustomerDetail = null;
        state.showAllLedger = false;
        renderMain();
      },
      onToggleAllLedger: async () => {
        state.allLedger = await api.getLedger();
        state.showAllLedger = true;
        state.selectedCustomerDetail = null;
        renderMain();
      },
      onOpenNewCustomer: openNewCustomerSheet,
    });
    els.viewRoot.innerHTML = view.html;
    view.bind(els.viewRoot);
    syncInputDock();
    return;
  }

  if (state.route === "packing") {
    const view = renderPackingView({
      orders: state.orders,
      onUpdatePacking: async (orderId, nextStatus) => {
        await api.updatePacking(orderId, nextStatus);
        await refreshData();
      },
    });
    els.viewRoot.innerHTML = view.html;
    view.bind(els.viewRoot);
    syncInputDock();
    return;
  }

  if (state.route === "trace") {
    const view = renderTraceView({
      orders: state.orders,
      lastCounterResponse: state.lastCounterResponse,
      expandedOrderIds: state.expandedTraceIds,
      onToggleExpand: (oid) => {
        if (state.expandedTraceIds.has(oid)) {
          state.expandedTraceIds.delete(oid);
        } else {
          state.expandedTraceIds.add(oid);
        }
        renderMain();
      },
    });
    els.viewRoot.innerHTML = view.html;
    view.bind(els.viewRoot);
    syncInputDock();
    return;
  }

  let html = "";
  switch (state.route) {
    case "settings":
      html = renderSettingsView();
      break;
    default:
      html = "";
  }
  els.viewRoot.innerHTML = html;
  syncInputDock();

  const settingsForm = document.getElementById("settings-form");
  if (settingsForm) {
    settingsForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const shop_name = document.getElementById("setting-shop-name").value.trim();
      const always_speak = document.getElementById("setting-always-speak").checked;
      const msgEl = document.getElementById("settings-save-msg");
      try {
        state.settings = await api.patchSettings({ shop_name, always_speak });
        applyBrand();
        msgEl.textContent = t("saved_ok");
      } catch (err) {
        msgEl.textContent = err.message || t("error_generic");
      }
    });
  }
}

function navigate(route) {
  state.route = route;
  renderNav();
  renderMain();
}

async function refreshData() {
  try {
    const [health, settings, customers, orders, inbox, queue, samples] = await Promise.all([
      api.health(),
      api.getSettings(),
      api.getCustomers(),
      api.getOrders(),
      api.getInbox(),
      api.getQueue(),
      api.getSamples(),
    ]);
    state.health = health;
    state.settings = settings;
    state.customers = customers || [];
    state.orders = orders || [];
    state.inbox = inbox || { pending_count: 0, orders: [], queued: [] };
    state.queue = queue || [];
    state.samples = samples || [];
    applyBrand();
    renderNav();
    renderMain();
  } catch {
    renderMain();
  }
}

function handleTablistKeys(container) {
  container.addEventListener("keydown", (e) => {
    const tabs = Array.from(container.querySelectorAll('[role="tab"]'));
    const idx = tabs.indexOf(document.activeElement);
    if (idx === -1) return;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      tabs[(idx + 1) % tabs.length].focus();
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      tabs[(idx - 1 + tabs.length) % tabs.length].focus();
    }
  });
}

function bindEvents() {
  for (const btn of [els.mobileLangBtn, els.sideLangBtn]) {
    if (btn) {
      btn.addEventListener("click", () => {
        const next = toggleLang();
        api.patchSettings({ language: next }).catch(() => {});
      });
    }
  }

  window.addEventListener("dukaan:langchange", () => {
    applyBrand();
    renderLangButtons();
    renderNav();
    renderMain();
  });

  els.sheetClose.addEventListener("click", closeMoreSheet);
  els.sheetBackdrop.addEventListener("click", (e) => {
    if (e.target === els.sheetBackdrop) closeMoreSheet();
  });

  els.guidedClose.addEventListener("click", closeModalSheet);
  els.guidedBackdrop.addEventListener("click", (e) => {
    if (e.target === els.guidedBackdrop) closeModalSheet();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeMoreSheet();
      closeModalSheet();
    }
  });

  els.sheetBackdrop.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || els.sheetBackdrop.hidden) return;
    const focusables = Array.from(
      els.sheetBackdrop.querySelectorAll("button, [href], input, select, textarea")
    );
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  });

  handleTablistKeys(els.bottomNav);
  handleTablistKeys(els.sideList);
}

setLang(getLang());
applyBrand();
renderLangButtons();
renderNav();
renderMain();
bindEvents();
refreshData();
