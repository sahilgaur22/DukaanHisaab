import { formatINR, formatNum, getLang, t } from "../i18n.js";
import { renderClarifySection } from "./clarify_card.js";

const APPROVE_PHRASES = new Set([
  "haan",
  "han",
  "ha",
  "yes",
  "ok",
  "okay",
  "approve",
  "pakka",
  "theek hai",
  "thik hai",
  "kar do",
  "haan kar do",
  "हाँ",
  "हां",
  "ठीक है",
  "मंज़ूर",
  "मंजूर",
  "पक्का",
]);

const REJECT_PHRASES = new Set([
  "nahi",
  "no",
  "cancel",
  "reject",
  "mat karo",
  "रद्द",
  "नहीं",
  "कैंसल",
]);

export function detectApprovalCommand(rawText) {
  const clean = String(rawText || "")
    .trim()
    .toLowerCase()
    .replaceAll(/[.,!?।]/g, "")
    .trim();
  if (!clean) return null;
  if (APPROVE_PHRASES.has(clean)) return "approve";
  if (REJECT_PHRASES.has(clean)) return "reject";
  return null;
}

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function sourceBadgeText(source) {
  const map = {
    counter_voice: t("source_counter_voice"),
    counter_text: t("source_counter_text"),
    customer_voice: t("source_customer_voice"),
    customer_text: t("source_customer_text"),
  };
  return map[source] || source;
}

function orderStatusPill(order) {
  if (order.status === "approved" || order.status === "packing" || order.status === "done") {
    return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("approved_label")}</span></span>`;
  }
  if (order.status === "rejected") {
    return `<span class="pill pill-over"><span aria-hidden="true">✕</span><span>${t("rejected_label")}</span></span>`;
  }
  return `<span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("needs_review")}</span></span>`;
}

export function renderOrderCard(order, { showActions = true, showApprovalHint = true } = {}) {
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

  const overdueHtml = order.overdue_warning
    ? `<div class="pill pill-over" style="margin-top:10px;"><span aria-hidden="true">▲</span><span>${escapeHtml(order.overdue_warning)}</span></div>`
    : "";

  const paymentSummary = `
    <div class="order-line-row">
      <span>${t("got_payment")}</span>
      <span class="tabular-nums">${formatINR(order.payment_received)}</span>
    </div>
    <div class="order-line-row" style="border-bottom:0;font-weight:700;">
      <span>${order.is_udhaar ? t("to_collect") : t("total_label")}</span>
      <span class="tabular-nums">${formatINR(order.is_udhaar ? order.udhaar_added : order.subtotal)}</span>
    </div>
  `;

  const canAct =
    showActions &&
    (order.status === "pending_approval" || order.status === "pending_clarification");

  const actionsHtml = canAct
    ? `
      ${
        order.status === "pending_approval" && showApprovalHint
          ? `<p class="muted" style="margin-top:10px;font-size:0.875rem;">${t("voice_approve_hint")}</p>`
          : ""
      }
      <div class="actions-row" style="margin-top:12px;">
        <button type="button" class="btn btn-primary" data-order-approve="${escapeHtml(order.id)}">${t("approve")}</button>
        <button type="button" class="btn btn-secondary" data-order-edit="${escapeHtml(order.id)}">${t("edit")}</button>
        <button type="button" class="btn btn-secondary" data-order-reject="${escapeHtml(order.id)}">${t("reject")}</button>
      </div>
    `
    : "";

  return `
    <article class="card" data-order-card="${escapeHtml(order.id)}">
      <div class="view-head">
        <div>
          <h3 style="margin:0;">${escapeHtml(order.customer_name || t("walk_in_customer"))}</h3>
          <p class="muted">${escapeHtml(sourceBadgeText(order.source))} · ${escapeHtml(order.raw_text)}</p>
        </div>
        ${orderStatusPill(order)}
      </div>
      ${overdueHtml}
      <div style="margin-top:10px;">
        ${itemsHtml}
        <div class="order-line-row" style="font-weight:700;">
          <span>${t("total_label")}</span>
          <span class="tabular-nums">${formatINR(order.subtotal)}</span>
        </div>
        ${paymentSummary}
      </div>
      ${renderClarifySection(order)}
      ${actionsHtml}
    </article>
  `;
}

export function renderEditOrderModal(order, customers) {
  const custOpts = (customers || [])
    .map(
      (c) =>
        `<option value="${escapeHtml(c.id)}" ${order.customer_id === c.id ? "selected" : ""}>${escapeHtml(c.name)} (${formatINR(c.balance)})</option>`
    )
    .join("");

  const itemRows = (order.items || [])
    .map(
      (it, idx) => `
      <div class="field-group" style="padding:8px 0;border-bottom:1px solid var(--divider);">
        <label class="field-label" for="edit-qty-${idx}">${escapeHtml(it.name)} (${escapeHtml(it.unit)})</label>
        <input id="edit-qty-${idx}" class="input-field tabular-nums" type="number" min="0.25" step="0.25" value="${Number(it.quantity)}" data-edit-item-index="${idx}">
      </div>`
    )
    .join("");

  return `
    <form id="edit-order-form" class="form-stack">
      <div class="field-group">
        <label class="field-label" for="edit-order-customer">${t("customer_label")}</label>
        <select id="edit-order-customer" class="input-field">
          <option value="">${t("walk_in_customer")}</option>
          ${custOpts}
        </select>
      </div>
      ${itemRows}
      <div class="field-group">
        <label class="field-label" for="edit-order-payment">${t("payment_label")}</label>
        <input id="edit-order-payment" class="input-field tabular-nums" type="number" min="0" step="1" value="${Number(order.payment_received || 0)}">
      </div>
      <label class="checkbox-row">
        <input id="edit-order-udhaar" type="checkbox" ${order.is_udhaar ? "checked" : ""}>
        <span>${t("mark_udhaar")}</span>
      </label>
      <div class="actions-row">
        <button class="btn btn-primary" type="submit">${t("save_and_approve")}</button>
        <span id="edit-order-err" class="muted" role="status"></span>
      </div>
    </form>
  `;
}

export function renderApprovalConfirmationBanner(approvalResult) {
  if (!approvalResult || !approvalResult.confirmation_draft) return "";
  const lang = getLang();
  const draftText =
    lang === "hi"
      ? approvalResult.confirmation_draft.hi
      : approvalResult.confirmation_draft.en;

  return `
    <section class="card" aria-live="polite">
      <div class="view-head">
        <span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("approved_label")}</span></span>
        <button type="button" class="btn btn-secondary" data-copy-draft="${escapeHtml(draftText)}">${t("copy_draft")}</button>
      </div>
      <p style="margin:10px 0 0;font-weight:600;">${escapeHtml(draftText)}</p>
    </section>
  `;
}
