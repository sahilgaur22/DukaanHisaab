async function request(path, options = {}) {
  const opts = {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  };
  if (opts.body instanceof FormData) {
    delete opts.headers["Content-Type"];
  }
  const res = await fetch(path, opts);
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const detail = (data && data.detail) || `HTTP ${res.status}`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

export const api = {
  health: () => request("/health"),
  getSettings: () => request("/api/settings"),
  patchSettings: (payload) =>
    request("/api/settings", { method: "PATCH", body: JSON.stringify(payload) }),
  getCustomers: (q = "") =>
    request(`/api/customers${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  getCustomerDetail: (id) => request(`/api/customers/${encodeURIComponent(id)}`),
  createCustomer: (payload) =>
    request("/api/customers", { method: "POST", body: JSON.stringify(payload) }),
  getPriceList: (q = "") =>
    request(`/api/price-list${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  getOrders: (status = "") =>
    request(`/api/orders${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  approveOrder: (id, payload = {}) =>
    request(`/api/orders/${encodeURIComponent(id)}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  rejectOrder: (id) =>
    request(`/api/orders/${encodeURIComponent(id)}/reject`, { method: "POST" }),
  clarifyOrder: (id, answer, inputType = "text") =>
    request(`/api/orders/${encodeURIComponent(id)}/clarify`, {
      method: "POST",
      body: JSON.stringify({ answer, input_type: inputType }),
    }),
  updatePacking: (id, status) =>
    request(`/api/orders/${encodeURIComponent(id)}/packing`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  getInbox: () => request("/api/inbox"),
  getLedger: (customerId = "") =>
    request(`/api/ledger${customerId ? `?customer_id=${encodeURIComponent(customerId)}` : ""}`),
  sendMessage: (payload) =>
    request("/api/message", { method: "POST", body: JSON.stringify(payload) }),
  getQueue: () => request("/api/queue"),
  flushQueue: () => request("/api/queue/flush", { method: "POST" }),
  getGuidedOptions: () => request("/api/guided/options"),
  createGuidedOrder: (payload) =>
    request("/api/orders/guided", { method: "POST", body: JSON.stringify(payload) }),
  getSamples: () => request("/api/samples"),
};
