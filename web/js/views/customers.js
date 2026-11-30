import { formatINR, formatNum, t } from "../i18n.js";
import { escapeHtml } from "./order_card.js";

function daysOverdue(cust) {
  if (!cust.balance || !cust.due_date) return 0;
  const diff = Math.floor((Date.parse(new Date().toISOString().slice(0, 10)) - Date.parse(cust.due_date)) / 86400000);
  return Math.max(0, diff);
}

function customerStatusPill(cust) {
  const overdue = daysOverdue(cust);
  if (overdue > 0) {
    return `<span class="pill pill-over"><span aria-hidden="true">▲</span><span>${t("overdue_days", { days: formatNum(overdue) })}</span></span>`;
  }
  if (cust.balance > 0) {
    return `<span class="pill pill-pend"><span aria-hidden="true">!</span><span>${t("to_collect")}</span></span>`;
  }
  return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("settled_label")}</span></span>`;
}

function entryTypePill(entryType) {
  if (entryType === "udhaar") {
    return `<span class="pill pill-pend"><span aria-hidden="true">+</span><span>${t("entry_udhaar")}</span></span>`;
  }
  if (entryType === "payment") {
    return `<span class="pill pill-ok"><span aria-hidden="true">✓</span><span>${t("entry_payment")}</span></span>`;
  }
  return `<span class="pill pill-info"><span aria-hidden="true">•</span><span>${t("entry_cash")}</span></span>`;
}

function renderLedgerTable(entries) {
  if (!entries || !entries.length) {
    return `<p class="muted">${t("no_pending_balances")}</p>`;
  }
  const rows = entries
    .map(
      (e) => `
      <tr>
        <td class="tabular-nums">${escapeHtml((e.created_at || "").slice(0, 10))}</td>
        <td>${entryTypePill(e.entry_type)}</td>
        <td>${escapeHtml(e.customer_name || "")}</td>
        <td>${escapeHtml(e.note || "")}</td>
        <td class="num-col">${formatINR(e.amount)}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="table-wrap">
      <table class="ledger-table">
        <thead>
          <tr>
            <th>${t("date_col")}</th>
            <th>${t("type_col")}</th>
            <th>${t("customer_label")}</th>
            <th>${t("note_col")}</th>
            <th class="num-col">${t("amount_col")}</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

export function renderCustomersView({
  customers,
  selectedDetail,
  showAllLedger,
  allLedger,
  searchQuery,
  onlyWithBalance = false,
  onSearch,
  onSelectCustomer,
  onBackToList,
  onToggleAllLedger,
  onOpenNewCustomer,
}) {
  const titleKey = onlyWithBalance ? "nav_to_collect" : "nav_customers";

  if (selectedDetail) {
    const c = selectedDetail.customer;
    const entries = [...(selectedDetail.ledger || [])].reverse();
    const html = `
      <div class="view-head">
        <div>
          <h2 class="view-title">${escapeHtml(c.name)}</h2>
          <p class="muted">${escapeHtml(c.locality || "")} ${c.phone ? "· " + escapeHtml(c.phone) : ""}</p>
        </div>
        <button type="button" class="btn btn-secondary" data-action="back-customers">${t("back_to_customers")}</button>
      </div>
      <div class="cards-grid">
        <article class="card">
          <p class="muted">${t("to_collect")}</p>
          <p class="kpi-value tabular-nums">${formatINR(c.balance)}</p>
        </article>
        <article class="card">
          <p class="muted">${t("credit_limit_label")}</p>
          <p class="kpi-value tabular-nums">${formatINR(c.credit_limit)}</p>
        </article>
      </div>
      <section class="card">
        <div class="view-head" style="margin-bottom:10px;">
          <h3 style="margin:0;">${t("view_ledger")}</h3>
          ${customerStatusPill(c)}
        </div>
        ${renderLedgerTable(entries)}
      </section>
    `;
    return {
      html,
      bind(root) {
        const backBtn = root.querySelector('[data-action="back-customers"]');
        if (backBtn) backBtn.addEventListener("click", onBackToList);
      },
    };
  }

  if (showAllLedger) {
    const html = `
      <div class="view-head">
        <h2 class="view-title">${t("all_ledger")}</h2>
        <button type="button" class="btn btn-secondary" data-action="back-customers">${t("back_to_customers")}</button>
      </div>
      <section class="card">${renderLedgerTable(allLedger)}</section>
    `;
    return {
      html,
      bind(root) {
        const backBtn = root.querySelector('[data-action="back-customers"]');
        if (backBtn) backBtn.addEventListener("click", onBackToList);
      },
    };
  }

  const q = (searchQuery || "").trim().toLowerCase();
  let list = customers || [];
  if (onlyWithBalance) {
    list = list.filter((c) => Number(c.balance || 0) > 0);
  }
  if (q) {
    list = list.filter(
      (c) =>
        (c.name || "").toLowerCase().includes(q) ||
        (c.locality || "").toLowerCase().includes(q) ||
        (c.phone || "").includes(q)
    );
  }

  const cardsHtml = list.length
    ? list
        .map(
          (c) => `
          <article class="card">
            <div class="view-head">
              <div>
                <h3 style="margin:0;">${escapeHtml(c.name)}</h3>
                <p class="muted">${escapeHtml(c.locality || "")} ${c.phone ? "· " + escapeHtml(c.phone) : ""}</p>
              </div>
              ${customerStatusPill(c)}
            </div>
            <div class="order-line-row" style="margin-top:10px;font-weight:700;border-bottom:0;">
              <span>${t("to_collect")}</span>
              <span class="tabular-nums">${formatINR(c.balance)}</span>
            </div>
            <div class="actions-row" style="margin-top:10px;">
              <button type="button" class="btn btn-primary" data-cust-ledger="${escapeHtml(c.id)}">${t("view_ledger")}</button>
            </div>
          </article>`
        )
        .join("")
    : `<section class="card"><p class="muted">${t("no_pending_balances")}</p></section>`;

  const html = `
    <div class="view-head">
      <h2 class="view-title">${t(titleKey)}</h2>
      <div class="actions-row">
        <button type="button" class="btn btn-secondary" data-action="all-ledger">${t("all_ledger")}</button>
        <button type="button" class="btn btn-primary" data-action="new-customer">${t("add_customer")}</button>
      </div>
    </div>
    <section class="card" style="padding:14px;">
      <label class="sr-only" for="customer-search-input">${t("search_customers")}</label>
      <input id="customer-search-input" class="input-field" style="width:100%;" type="search" value="${escapeHtml(searchQuery || "")}" placeholder="${t("search_customers")}">
    </section>
    <div class="cards-grid">${cardsHtml}</div>
  `;

  return {
    html,
    bind(root) {
      const searchEl = root.querySelector("#customer-search-input");
      if (searchEl) {
        searchEl.addEventListener("input", (e) => onSearch(e.target.value));
      }
      root.querySelectorAll("[data-cust-ledger]").forEach((btn) => {
        btn.addEventListener("click", () => onSelectCustomer(btn.getAttribute("data-cust-ledger")));
      });
      const allBtn = root.querySelector('[data-action="all-ledger"]');
      if (allBtn) allBtn.addEventListener("click", onToggleAllLedger);
      const newBtn = root.querySelector('[data-action="new-customer"]');
      if (newBtn) newBtn.addEventListener("click", onOpenNewCustomer);
    },
  };
}

export function renderNewCustomerModal() {
  return `
    <form id="new-customer-form" class="form-stack">
      <div class="field-group">
        <label class="field-label" for="new-cust-name">${t("customer_label")}</label>
        <input id="new-cust-name" class="input-field" type="text" required>
      </div>
      <div class="field-group">
        <label class="field-label" for="new-cust-phone">${t("phone_label")}</label>
        <input id="new-cust-phone" class="input-field" type="tel">
      </div>
      <div class="field-group">
        <label class="field-label" for="new-cust-locality">${t("locality_label")}</label>
        <input id="new-cust-locality" class="input-field" type="text">
      </div>
      <div class="actions-row">
        <button class="btn btn-primary" type="submit">${t("save")}</button>
        <span id="new-cust-err" class="muted" role="status"></span>
      </div>
    </form>
  `;
}
