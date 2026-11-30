import { api } from "../api.js";
import { BRAND_NAME } from "../brand.js";
import { formatINR, formatNum, getLang, t } from "../i18n.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderOrderPreviewCard(order) {
  if (!order) return "";
  const itemsHtml = (order.items || [])
    .map(
      (it) => `
      <div class="order-line-row">
        <span>${escapeHtml(it.name)} × ${formatNum(it.quantity)} ${escapeHtml(it.unit)}</span>
        <span class="tabular-nums">${formatINR(it.line_total)}</span>
      </div>`
    )
    .join("");

  const warningHtml = order.overdue_warning
    ? `<div class="pill pill-over" style="margin-top:10px;"><span aria-hidden="true">▲</span><span>${escapeHtml(order.overdue_warning)}</span></div>`
    : "";

  return `
    <article class="card" style="margin-top:12px;">
      <div class="view-head">
        <div>
          <h3 style="margin:0;">${escapeHtml(order.customer_name || t("walk_in_customer"))}</h3>
          <p class="muted">${escapeHtml(order.raw_text)}</p>
        </div>
        <span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("needs_review")}</span></span>
      </div>
      ${warningHtml}
      <div style="margin-top:12px;">
        ${itemsHtml}
        <div class="order-line-row" style="font-weight:700;border-bottom:0;">
          <span>${t("total_label")}</span>
          <span class="tabular-nums">${formatINR(order.subtotal)}</span>
        </div>
      </div>
      <div class="actions-row" style="margin-top:14px;">
        <button type="button" class="btn btn-primary" data-action="quick-approve" data-order-id="${escapeHtml(order.id)}">${t("approve")}</button>
        <button type="button" class="btn btn-secondary" data-action="go-approvals">${t("nav_approvals")}</button>
      </div>
    </article>
  `;
}

export function renderCounterHome({
  state,
  llmStatusPill,
  onSelectSample,
  onOpenGuided,
  onQuickApprove,
  onNavigate,
  onFlushQueue,
}) {
  const totalCollect = state.customers.reduce((acc, c) => acc + Number(c.balance || 0), 0);
  const pendingApprovals = state.orders.filter(
    (o) => o.status === "pending_approval" || o.status === "pending_clarification"
  );
  const queuedCount = (state.queue || []).filter((q) => q.status === "queued").length;
  const todayMs = Date.parse(new Date().toISOString().slice(0, 10));
  const overdueDaysList = state.customers
    .filter((c) => c.balance > 0 && c.due_date)
    .map((c) => Math.max(0, Math.floor((todayMs - Date.parse(c.due_date)) / 86400000)))
    .filter((d) => d > 0);
  const maxOverdue = overdueDaysList.length ? Math.max(...overdueDaysList) : 0;
  const shopName = (state.settings && state.settings.shop_name) || BRAND_NAME;

  const lang = getLang();
  const lastResp = state.lastCounterResponse;
  let feedbackHtml = "";
  if (lastResp) {
    const replyText = lang === "hi" ? lastResp.reply_hi : lastResp.reply_en;
    const pillClass = lastResp.queued ? "pill-pend" : "pill-ok";
    const pillIcon = lastResp.queued ? "!" : "✓";
    const pillText = lastResp.queued ? t("queued_offline_title") : t("draft_ready");
    feedbackHtml = `
      <section class="card" aria-live="polite">
        <div class="view-head">
          <span class="pill ${pillClass}"><span aria-hidden="true">${pillIcon}</span><span>${pillText}</span></span>
          <span class="muted">${escapeHtml(lastResp.llm_status || "")}</span>
        </div>
        <p style="margin:10px 0 0;font-weight:600;">${escapeHtml(replyText)}</p>
        ${renderOrderPreviewCard(lastResp.order)}
      </section>
    `;
  }

  const samples = (state.samples || []).slice(0, 3);
  const samplesHtml = samples.length
    ? `<div class="sample-chips">${samples
        .map(
          (s) =>
            `<button type="button" class="btn btn-secondary sample-chip" data-sample-text="${escapeHtml(s.text)}">${escapeHtml(s.text)}</button>`
        )
        .join("")}</div>`
    : "";

  const queueBanner =
    queuedCount > 0
      ? `<section class="card">
           <div class="view-head">
             <span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("queued_offline_title")}: ${formatNum(queuedCount)}</span></span>
             <button type="button" class="btn btn-secondary" data-action="flush-queue">${t("flush_queue")}</button>
           </div>
         </section>`
      : "";

  const html = `
    <div class="view-head">
      <div>
        <h2 class="view-title">${t("nav_home")}</h2>
        <p class="muted">${escapeHtml(shopName)}</p>
      </div>
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        ${llmStatusPill()}
        <button type="button" class="btn btn-secondary" data-action="open-guided">${t("guided_entry")}</button>
      </div>
    </div>

    <div class="cards-grid">
      <article class="card">
        <p class="muted">${t("to_collect")}</p>
        <p class="kpi-value tabular-nums">${formatINR(totalCollect)}</p>
      </article>
      <article class="card">
        <p class="muted">${t("pending_approvals_title")}</p>
        <p class="kpi-value tabular-nums">${formatNum(pendingApprovals.length)}</p>
      </article>
      <article class="card">
        <p class="muted">${t("today_orders")}</p>
        <p class="kpi-value tabular-nums">${formatNum(state.orders.length)}</p>
      </article>
      <article class="card">
        <p class="muted">${t("nav_inbox")}</p>
        <p class="kpi-value tabular-nums">${formatNum(state.inbox.pending_count || 0)}</p>
      </article>
    </div>

    ${queueBanner}
    ${feedbackHtml}

    <section class="card">
      <div class="view-head">
        <h3 style="margin:0;">${t("counter_mode_title")}</h3>
        <span class="pill ${maxOverdue > 0 ? "pill-over" : "pill-ok"}">
          <span aria-hidden="true">${maxOverdue > 0 ? "▲" : "✓"}</span>
          <span>${maxOverdue > 0 ? t("overdue_days", { days: maxOverdue }) : t("got_payment")}</span>
        </span>
      </div>
      <p class="muted" style="margin-top:6px;">${t("counter_hint")}</p>
      ${samplesHtml}
    </section>
  `;

  return {
    html,
    bind(root) {
      root.querySelectorAll("[data-sample-text]").forEach((btn) => {
        btn.addEventListener("click", () => onSelectSample(btn.getAttribute("data-sample-text") || ""));
      });
      const guidedBtn = root.querySelector('[data-action="open-guided"]');
      if (guidedBtn) guidedBtn.addEventListener("click", onOpenGuided);

      const flushBtn = root.querySelector('[data-action="flush-queue"]');
      if (flushBtn) flushBtn.addEventListener("click", onFlushQueue);

      const goApprovals = root.querySelector('[data-action="go-approvals"]');
      if (goApprovals) goApprovals.addEventListener("click", () => onNavigate("approvals"));

      const approveBtn = root.querySelector('[data-action="quick-approve"]');
      if (approveBtn) {
        approveBtn.addEventListener("click", () =>
          onQuickApprove(approveBtn.getAttribute("data-order-id"))
        );
      }
    },
  };
}

export function renderGuidedModalBody(options) {
  const customers = options.customers || [];
  const priceList = options.price_list || [];
  const custOpts = customers
    .map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(c.name)} (${formatINR(c.balance)})</option>`)
    .join("");
  const itemOpts = priceList
    .map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)} (${formatINR(p.price_per_unit)}/${escapeHtml(p.unit)})</option>`)
    .join("");

  return `
    <form id="guided-form" class="form-stack">
      <div class="field-group">
        <label class="field-label" for="guided-customer">${t("customer_label")}</label>
        <select id="guided-customer" class="input-field">
          <option value="">${t("walk_in_customer")}</option>
          ${custOpts}
        </select>
      </div>
      <div class="field-group">
        <label class="field-label" for="guided-item">${t("item_label")}</label>
        <select id="guided-item" class="input-field">
          <option value="">—</option>
          ${itemOpts}
        </select>
      </div>
      <div class="cards-grid">
        <div class="field-group">
          <label class="field-label" for="guided-qty">${t("quantity_label")}</label>
          <input id="guided-qty" class="input-field tabular-nums" type="number" min="0.25" step="0.25" value="1">
        </div>
        <div class="field-group">
          <label class="field-label" for="guided-payment">${t("payment_label")}</label>
          <input id="guided-payment" class="input-field tabular-nums" type="number" min="0" step="1" value="0">
        </div>
      </div>
      <label class="checkbox-row">
        <input id="guided-udhaar" type="checkbox">
        <span>${t("mark_udhaar")}</span>
      </label>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <button class="btn btn-primary" type="submit">${t("save")}</button>
        <span id="guided-err" class="muted" role="status"></span>
      </div>
    </form>
  `;
}
