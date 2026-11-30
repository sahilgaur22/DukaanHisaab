import { formatNum, getLang, t } from "../i18n.js";
import { mountInputBar } from "../input_bar.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function renderClarifySection(order) {
  if (!order || order.status !== "pending_clarification" || !order.clarifications || !order.clarifications.length) {
    return "";
  }
  const q = order.clarifications[0];
  const lang = getLang();
  const prompt = lang === "hi" ? q.prompt_hi : q.prompt_en;
  const qNum = Math.min(2, Math.max(1, Number(order.clarification_count || 1)));

  const chipsHtml = (q.options || []).length
    ? `<div class="quick-chips">
         ${q.options
           .map(
             (opt) =>
               `<button type="button" class="quick-chip" data-clarify-order="${escapeHtml(order.id)}" data-clarify-value="${escapeHtml(opt.value)}">${escapeHtml(opt.label)}</button>`
           )
           .join("")}
       </div>`
    : "";

  return `
    <div class="clarify-box" data-clarify-box="${escapeHtml(order.id)}">
      <div class="view-head">
        <span class="pill pill-pend"><span aria-hidden="true">?</span><span>${t("clarify_step", { n: formatNum(qNum) })}</span></span>
      </div>
      <p style="margin:0;font-weight:600;">${escapeHtml(prompt)}</p>
      ${chipsHtml}
      <div data-clarify-input="${escapeHtml(order.id)}"></div>
    </div>
  `;
}

export function bindClarifySections(root, onClarify) {
  if (!root || typeof onClarify !== "function") return [];
  const controllers = [];

  root.querySelectorAll("[data-clarify-order]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const orderId = btn.getAttribute("data-clarify-order");
      const val = btn.getAttribute("data-clarify-value") || "";
      onClarify(orderId, val, "text");
    });
  });

  root.querySelectorAll("[data-clarify-input]").forEach((slot) => {
    const orderId = slot.getAttribute("data-clarify-input");
    const bar = mountInputBar(slot, {
      placeholderKey: "clarify_placeholder",
      onSubmit: (text, inputType) => onClarify(orderId, text, inputType),
    });
    if (bar) controllers.push(bar);
  });

  return controllers;
}
