import { formatNum, t } from "../i18n.js";
import { bindClarifySections } from "./clarify_card.js";
import {
  escapeHtml,
  renderApprovalConfirmationBanner,
  renderOrderCard,
} from "./order_card.js";

export function renderApprovalsView({
  orders,
  queue,
  lastApproval,
  onApprove,
  onEdit,
  onReject,
  onClarify,
  onFlushQueue,
  onCopyDraft,
}) {
  const pending = (orders || []).filter(
    (o) => o.status === "pending_approval" || o.status === "pending_clarification"
  );
  const queued = (queue || []).filter((q) => q.status === "queued");

  const queueHtml = queued.length
    ? `<section class="card">
         <div class="view-head">
           <span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("queued_offline_title")}: ${formatNum(queued.length)}</span></span>
           <button type="button" class="btn btn-secondary" data-action="approvals-flush">${t("flush_queue")}</button>
         </div>
         <div style="margin-top:10px;">
           ${queued
             .map(
               (q) =>
                 `<div class="order-line-row"><span>${escapeHtml(q.text)}</span><span class="muted">${escapeHtml(q.source)}</span></div>`
             )
             .join("")}
         </div>
       </section>`
    : "";

  const listHtml = pending.length
    ? pending.map((o) => renderOrderCard(o)).join("")
    : `<section class="card"><p class="muted">${t("no_pending_orders")}</p></section>`;

  const html = `
    <div class="view-head">
      <h2 class="view-title">${t("nav_approvals")}</h2>
      <span class="pill pill-pend"><span aria-hidden="true">!</span><span class="tabular-nums">${formatNum(pending.length)}</span></span>
    </div>
    ${renderApprovalConfirmationBanner(lastApproval)}
    ${queueHtml}
    <div style="display:grid;gap:14px;">${listHtml}</div>
  `;

  return {
    html,
    bind(root) {
      const flushBtn = root.querySelector('[data-action="approvals-flush"]');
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
      root.querySelectorAll("[data-copy-draft]").forEach((btn) => {
        btn.addEventListener("click", () => onCopyDraft(btn.getAttribute("data-copy-draft"), btn));
      });
      bindClarifySections(root, onClarify);
    },
  };
}
