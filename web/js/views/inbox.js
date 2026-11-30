import { formatNum, t } from "../i18n.js";
import { bindClarifySections } from "./clarify_card.js";
import { escapeHtml, renderOrderCard } from "./order_card.js";

export function renderInboxView({
  inbox,
  onApprove,
  onEdit,
  onReject,
  onClarify,
  onFlushQueue,
}) {
  const orders = inbox.orders || [];
  const queued = inbox.queued || [];

  const queuedHtml = queued.length
    ? `<section class="card">
         <div class="view-head">
           <span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("queued_offline_title")}: ${formatNum(queued.length)}</span></span>
           <button type="button" class="btn btn-secondary" data-action="inbox-flush">${t("flush_queue")}</button>
         </div>
         <div style="margin-top:10px;display:grid;gap:8px;">
           ${queued
             .map(
               (q) =>
                 `<div class="order-line-row"><span>${escapeHtml(q.text)}</span><span class="muted">${escapeHtml(q.source)}</span></div>`
             )
             .join("")}
         </div>
       </section>`
    : "";

  const ordersHtml = orders.length
    ? orders.map((order) => renderOrderCard(order, { showApprovalHint: false })).join("")
    : `<section class="card"><p class="muted">${t("no_inbox_messages")}</p></section>`;

  const html = `
    <div class="view-head">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <h2 class="view-title">${t("nav_inbox")}</h2>
        <span class="pill pill-info"><span aria-hidden="true">●</span><span>${t("simulated_whatsapp")}</span></span>
      </div>
      <a class="btn btn-secondary" href="/customer">${t("open_customer_chat")}</a>
    </div>
    ${queuedHtml}
    <div style="display:grid;gap:14px;">${ordersHtml}</div>
  `;

  return {
    html,
    bind(root) {
      const flushBtn = root.querySelector('[data-action="inbox-flush"]');
      if (flushBtn) flushBtn.addEventListener("click", onFlushQueue);

      root.querySelectorAll("[data-order-approve]").forEach((btn) => {
        btn.addEventListener("click", () => onApprove(btn.getAttribute("data-order-approve")));
      });
      root.querySelectorAll("[data-order-edit]").forEach((btn) => {
        btn.addEventListener("click", () => onEdit(btn.getAttribute("data-order-edit")));
      });
      root.querySelectorAll("[data-order-reject]").forEach((btn) => {
        btn.addEventListener("click", () => onReject(btn.getAttribute("data-order-reject")));
      });
      bindClarifySections(root, onClarify);
    },
  };
}
