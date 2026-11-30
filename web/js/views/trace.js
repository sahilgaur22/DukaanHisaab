import { formatNum, t } from "../i18n.js";
import { escapeHtml } from "./order_card.js";

function stepPill(status) {
  if (status === "ok") {
    return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>ok</span></span>`;
  }
  if (status === "warning" || status === "ambiguous" || status === "handed_to_owner") {
    return `<span class="pill pill-pend"><span aria-hidden="true">!</span><span>${escapeHtml(status)}</span></span>`;
  }
  return `<span class="pill pill-info"><span aria-hidden="true">•</span><span>${escapeHtml(status)}</span></span>`;
}

export function renderTraceView({ orders, lastCounterResponse, expandedOrderIds, onToggleExpand }) {
  const items = [...(orders || [])];
  if (
    lastCounterResponse &&
    lastCounterResponse.order &&
    !items.some((o) => o.id === lastCounterResponse.order.id)
  ) {
    items.unshift(lastCounterResponse.order);
  }

  const listHtml = items.length
    ? items
        .map((ord) => {
          const isOpen = expandedOrderIds.has(ord.id);
          const stepsHtml = (ord.trace || [])
            .map(
              (st) => `
              <div class="trace-step">
                <div class="view-head">
                  <strong>${escapeHtml(st.step)}</strong>
                  ${stepPill(st.status)}
                </div>
                <p class="muted" style="margin:6px 0 0;">${escapeHtml(st.detail)}</p>
              </div>`
            )
            .join("");

          return `
            <article class="card">
              <div class="view-head">
                <div>
                  <h3 style="margin:0;">${escapeHtml(ord.customer_name || t("walk_in_customer"))}</h3>
                  <p class="muted">${t("raw_input_label")}: ${escapeHtml(ord.raw_text)}</p>
                  <p class="muted">${t("normalized_label")}: ${escapeHtml(ord.normalized_text || ord.raw_text)}</p>
                </div>
                <button
                  type="button"
                  class="btn btn-secondary"
                  aria-expanded="${String(isOpen)}"
                  data-trace-toggle="${escapeHtml(ord.id)}"
                >${isOpen ? t("hide_trace") : t("show_trace")} (<span class="tabular-nums">${formatNum((ord.trace || []).length)}</span>)</button>
              </div>
              ${isOpen ? `<div class="trace-timeline">${stepsHtml}</div>` : ""}
            </article>
          `;
        })
        .join("")
    : `<section class="card"><p class="muted">${t("no_trace_yet")}</p></section>`;

  const html = `
    <div class="view-head">
      <h2 class="view-title">${t("nav_trace")}</h2>
    </div>
    <div style="display:grid;gap:14px;">${listHtml}</div>
  `;

  return {
    html,
    bind(root) {
      root.querySelectorAll("[data-trace-toggle]").forEach((btn) => {
        btn.addEventListener("click", () => onToggleExpand(btn.getAttribute("data-trace-toggle")));
      });
    },
  };
}
