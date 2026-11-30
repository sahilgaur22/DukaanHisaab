import { formatNum, t } from "../i18n.js";
import { escapeHtml } from "./order_card.js";

function packingStatusPill(status) {
  if (status === "done") {
    return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("packing_status_done")}</span></span>`;
  }
  if (status === "packing") {
    return `<span class="pill pill-info"><span aria-hidden="true">•</span><span>${t("packing_status_packing")}</span></span>`;
  }
  return `<span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("packing_status_approved")}</span></span>`;
}

export function renderPackingView({ orders, onUpdatePacking }) {
  const packable = (orders || []).filter((o) =>
    ["approved", "packing", "done"].includes(o.status) && (o.items || []).length > 0
  );

  // Aggregate items from active ("approved" / "packing") orders
  const summaryMap = new Map();
  for (const ord of packable) {
    if (ord.status === "done") continue;
    for (const it of ord.items || []) {
      const key = `${it.name}__${it.unit}`;
      const prev = summaryMap.get(key) || { name: it.name, unit: it.unit, quantity: 0 };
      prev.quantity += Number(it.quantity || 0);
      summaryMap.set(key, prev);
    }
  }

  const summaryRows = Array.from(summaryMap.values())
    .map(
      (s) => `
      <div class="order-line-row">
        <span>${escapeHtml(s.name)}</span>
        <span class="tabular-nums">${formatNum(s.quantity)} ${escapeHtml(s.unit)}</span>
      </div>`
    )
    .join("");

  const summaryHtml = summaryRows
    ? `<section class="card">
         <h3 style="margin:0 0 8px;">${t("packing_summary")}</h3>
         ${summaryRows}
       </section>`
    : "";

  const cardsHtml = packable.length
    ? packable
        .map((ord) => {
          const items = (ord.items || [])
            .map(
              (it) =>
                `<div class="order-line-row"><span>${escapeHtml(it.name)}</span><span class="tabular-nums">${formatNum(it.quantity)} ${escapeHtml(it.unit)}</span></div>`
            )
            .join("");

          let btnHtml = "";
          if (ord.status === "approved") {
            btnHtml = `<button type="button" class="btn btn-secondary" data-pack-id="${escapeHtml(ord.id)}" data-pack-next="packing">${t("start_packing")}</button>`;
          } else if (ord.status === "packing") {
            btnHtml = `<button type="button" class="btn btn-primary" data-pack-id="${escapeHtml(ord.id)}" data-pack-next="done">${t("mark_done")}</button>`;
          }

          return `
            <article class="card">
              <div class="view-head">
                <h3 style="margin:0;">${escapeHtml(ord.customer_name || t("walk_in_customer"))}</h3>
                ${packingStatusPill(ord.status)}
              </div>
              <div style="margin-top:10px;">${items}</div>
              ${btnHtml ? `<div class="actions-row" style="margin-top:12px;">${btnHtml}</div>` : ""}
            </article>
          `;
        })
        .join("")
    : `<section class="card"><p class="muted">${t("no_packing_items")}</p></section>`;

  const html = `
    <div class="view-head">
      <h2 class="view-title">${t("nav_packing")}</h2>
    </div>
    ${summaryHtml}
    <div class="cards-grid">${cardsHtml}</div>
  `;

  return {
    html,
    bind(root) {
      root.querySelectorAll("[data-pack-id]").forEach((btn) => {
        btn.addEventListener("click", () =>
          onUpdatePacking(btn.getAttribute("data-pack-id"), btn.getAttribute("data-pack-next"))
        );
      });
    },
  };
}
