/**
 * Centralized API client for DompetAI.
 *
 * - Default base URL is "" (relative `/api/*`) for 1-origin Proxmox PWA behind Caddy/Nginx.
 * - For Capacitor APK or cross-origin dev, set `VITE_API_BASE_URL` or override in Settings.
 * - Optional Bearer token (`APP_ACCESS_TOKEN`) can be stored in localStorage via Settings.
 */

const STORAGE_BASE_KEY = 'dompetai_api_base';
const STORAGE_TOKEN_KEY = 'dompetai_access_token';

export function getApiBaseUrl() {
  try {
    const saved = localStorage.getItem(STORAGE_BASE_KEY);
    if (saved !== null && saved.trim() !== '') {
      return saved.trim().replace(/\/+$/, '');
    }
  } catch {
    // ignore storage errors
  }
  return (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
}

export function getAccessToken() {
  try {
    return (localStorage.getItem(STORAGE_TOKEN_KEY) || '').trim();
  } catch {
    return '';
  }
}

export function saveConnectionSettings({ baseUrl, token }) {
  const cleanBase = (baseUrl || '').trim().replace(/\/+$/, '');
  const cleanToken = (token || '').trim();
  if (cleanBase) localStorage.setItem(STORAGE_BASE_KEY, cleanBase);
  else localStorage.removeItem(STORAGE_BASE_KEY);
  if (cleanToken) localStorage.setItem(STORAGE_TOKEN_KEY, cleanToken);
  else localStorage.removeItem(STORAGE_TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

async function request(path, options = {}) {
  const base = getApiBaseUrl();
  const token = getAccessToken();
  const headers = { ...(options.headers || {}) };

  const isFormData = options.body instanceof FormData;
  if (options.body !== undefined && !isFormData && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let res;
  try {
    res = await fetch(`${base}${path}`, {
      ...options,
      headers,
      body: isFormData || options.body === undefined ? options.body : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError('Tidak dapat terhubung ke server backend.', 0);
  }

  if (res.status === 204) {
    return null;
  }

  const contentType = res.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await res.json() : await res.text();

  if (!res.ok) {
    const detail =
      data && typeof data === 'object' && 'detail' in data
        ? typeof data.detail === 'string'
          ? data.detail
          : JSON.stringify(data.detail)
        : `HTTP ${res.status}`;
    throw new ApiError(detail, res.status, data);
  }

  return data;
}

export const api = {
  health: () => request('/api/health'),

  // Wallets
  listWallets: (includeInactive = false) =>
    request(`/api/wallets?include_inactive=${includeInactive}`),
  createWallet: (payload) => request('/api/wallets', { method: 'POST', body: payload }),
  updateWallet: (id, payload) => request(`/api/wallets/${id}`, { method: 'PATCH', body: payload }),
  deleteWallet: (id) => request(`/api/wallets/${id}`, { method: 'DELETE' }),

  // Categories
  listCategories: (kind = '', includeInactive = false) => {
    const qs = new URLSearchParams();
    if (kind) qs.set('kind', kind);
    if (includeInactive) qs.set('include_inactive', 'true');
    const q = qs.toString();
    return request(`/api/categories${q ? `?${q}` : ''}`);
  },
  updateCategory: (id, payload) =>
    request(`/api/categories/${id}`, { method: 'PATCH', body: payload }),

  // Summary
  getSummary: (month) => request(`/api/summary?month=${encodeURIComponent(month)}`),

  // Transactions
  listTransactions: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== '' && v !== null && v !== undefined) qs.set(k, String(v));
    });
    const q = qs.toString();
    return request(`/api/transactions${q ? `?${q}` : ''}`);
  },
  createTransaction: (payload) => request('/api/transactions', { method: 'POST', body: payload }),
  updateTransaction: (id, payload) =>
    request(`/api/transactions/${id}`, { method: 'PATCH', body: payload }),
  deleteTransaction: (id) => request(`/api/transactions/${id}`, { method: 'DELETE' }),
  restoreTransaction: (id) => request(`/api/transactions/${id}/restore`, { method: 'POST' }),

  // Chat & Receipt AI
  listChatMessages: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== '' && v !== null && v !== undefined) qs.set(k, String(v));
    });
    const q = qs.toString();
    return request(`/api/chat/messages${q ? `?${q}` : ''}`);
  },
  getChatHistory: () => request('/api/chat/history'),
  clearChatView: () => request('/api/chat/clear', { method: 'POST' }),
  parseChat: (message, source = 'chat') =>
    request('/api/chat/parse', { method: 'POST', body: { message, source } }),
  parseReceipt: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/api/receipt/parse', { method: 'POST', body: fd });
  },

  // Runtime LLM Settings (stored in backend SQLite `settings` table)
  getLLMSettings: () => request('/api/settings/llm'),
  updateLLMSettings: (payload) =>
    request('/api/settings/llm', { method: 'PUT', body: payload }),
  resetLLMSettings: () => request('/api/settings/llm', { method: 'DELETE' }),
  testLLMSettings: (payload = {}) =>
    request('/api/settings/llm/test', { method: 'POST', body: payload }),
};
