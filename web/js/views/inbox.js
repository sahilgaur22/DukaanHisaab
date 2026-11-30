import { formatINR, formatNum, t } from "../i18n.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function sourceLabel(source) {
  return source === "customer_voice" ? t("voice_channel") : t("text_channel");
}

function statusPill(order) {
  if (order.status === "approved" || order.status === "packing" || order.status === "done") {
    return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("got_payment")}</span></span>`;
  }
  if (order.is_overdue) {
    return `<span class="pill pill-over"><span aria-hidden="true">▲</span><span>${escapeHtml(order.overdue_warning || t("needs_review"))}</span></span>`;
  }
  return `<span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("needs_review")}</span></span>`;
}

export function renderInboxView({ inbox, onApprove, onReject, onFlushQueue }) {
  const orders = inbox.orders || [];
  const queued = inbox.queued || [];

  const queuedHtml = queued.length
    ? `<section class="card">
         <div class="view-head">
           <span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("queued_offline_title")}: ${formatNum(queued.length)}</span></span>
           <button type="button" class="btn btn-secondary" data-action="inbox-flush">${t("flush_queue")}</button>
         </div>
         <div style="margin-top:10px;display:grid;gap:8px;">
           ${queued.map((q) => `<div class="order-line-row"><span>${escapeHtml(q.text)}</span><span class="muted">${escapeHtml(sourceLabel(q.source))}</span></div>`).join("")}
         </div>
       </section>`
    : "";

  const ordersHtml = orders.length
    ? orders
        .map((order) => {
          const items = (order.items || [])
            .map(
              (it) =>
                `<div class="order-line-row"><span>${escapeHtml(it.name)} × ${formatNum(it.quantity)} ${escapeHtml(it.unit)}</span><span class="tabular-nums">${formatINR(it.line_total)}</span></div>`
            )
            .join("");
          const canAct = order.status === "pending_approval" || order.status === "pending_clarification";
          const actions = canAct
            ? `<div class="actions-row" style="margin-top:12px;">
                 <button type="button" class="btn btn-primary" data-inbox-approve="${escapeHtml(order.id)}">${t("approve")}</button>
                 <button type="button" class="btn btn-secondary" data-inbox-reject="${escapeHtml(order.id)}">${t("reject")}</button>
               </div>`
            : "";

          return `
            <article class="card">
              <div class="view-head">
                <div>
                  <h3 style="margin:0;">${escapeHtml(order.customer_name || t("walk_in_customer"))}</h3>
                  <p class="muted">${escapeHtml(sourceLabel(order.source))} · ${escapeHtml(order.raw_text)}</p>
                </div>
                ${statusPill(order)}
              </div>
              <div style="margin-top:10px;">
                ${items}
                <div class="order-line-row" style="font-weight:700;border-bottom:0;">
                  <span>${t("total_label")}</span>
                  <span class="tabular-nums">${formatINR(order.subtotal)}</span>
                </div>
              </div>
              ${actions}
            </article>
          `;
        })
        .join("")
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
      root.querySelectorAll("[data-inbox-approve]").forEach((btn) => {
        btn.addEventListener("click", () => onApprove(btn.getAttribute("data-inbox-approve")));
      });
      root.querySelectorAll("[data-inbox-reject]").forEach((btn) => {
        btn.addEventListener("click", () => onReject(btn.getAttribute("data-inbox-reject")));
      });
    },
  };
}
