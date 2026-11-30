export const NAV_ITEMS = [
  { id: "home", labelKey: "nav_home", mobilePrimary: true, icon: "home" },
  { id: "inbox", labelKey: "nav_inbox", mobilePrimary: true, icon: "inbox", badge: true },
  { id: "tocollect", labelKey: "nav_to_collect", mobilePrimary: true, icon: "collect" },
  { id: "customers", labelKey: "nav_customers", mobilePrimary: true, icon: "customers" },
  { id: "approvals", labelKey: "nav_approvals", mobilePrimary: false, icon: "approvals", badgeKey: "approvals" },
  { id: "packing", labelKey: "nav_packing", mobilePrimary: false, icon: "packing" },
  { id: "trace", labelKey: "nav_trace", mobilePrimary: false, icon: "trace" },
  { id: "settings", labelKey: "nav_settings", mobilePrimary: false, icon: "settings", bottomGroup: true },
];

const ICONS = {
  home: '<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  inbox: '<path d="M4 4h16v12h-4l-2 3h-4l-2-3H4z"/><path d="M4 16v4h16v-4"/>',
  collect: '<circle cx="12" cy="12" r="9"/><path d="M9 8h6M9 12h6M11 8c2 0 3 1.2 3 2.5S13 13 10.5 13L14 17"/>',
  customers: '<circle cx="9" cy="8" r="3.5"/><path d="M3 19a6 6 0 0 1 12 0"/><circle cx="17" cy="9" r="2.5"/><path d="M16 19a4.5 4.5 0 0 1 5-4"/>',
  approvals: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/>',
  packing: '<path d="M3 7l9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7"/><path d="M12 11v10"/>',
  trace: '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="12" r="2.5"/><circle cx="6" cy="18" r="2.5"/><path d="M8.5 7l7 4M15.5 13l-7 4"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3h.1a1.6 1.6 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8v.1a1.6 1.6 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z"/>',
  more: '<circle cx="6" cy="12" r="1.75" fill="currentColor"/><circle cx="12" cy="12" r="1.75" fill="currentColor"/><circle cx="18" cy="12" r="1.75" fill="currentColor"/>',
};

export function iconSvg(name) {
  const path = ICONS[name] || ICONS.home;
  return `<svg class="nav-icon" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}
