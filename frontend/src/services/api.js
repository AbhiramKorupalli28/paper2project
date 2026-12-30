const rawBase = (import.meta.env.VITE_API_BASE || import.meta.env.VITE_API_URL || '')
  .trim()
  .replace(/\/+$/, '');
const API_BASE = rawBase ? (rawBase.endsWith('/api') ? rawBase : `${rawBase}/api`) : '/api';

const TOKEN_STORAGE_KEY = 'p2p_access_token';

// Auto-capture ?token=... from URL once if present
try {
  const params = new URLSearchParams(window.location.search);
  const urlToken = params.get('token');
  if (urlToken && urlToken.trim()) {
    localStorage.setItem(TOKEN_STORAGE_KEY, urlToken.trim());
  }
} catch {
  // ignore
}

export function getAccessToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function setAccessToken(token) {
  try {
    const clean = (token || '').trim();
    if (clean) {
      localStorage.setItem(TOKEN_STORAGE_KEY, clean);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore
  }
}

function authHeaders(extra = {}) {
  const token = getAccessToken();
  if (!token) return extra;
  return {
    ...extra,
    Authorization: `Bearer ${token}`,
    'X-Access-Token': token,
  };
}

async function handleResponse(res) {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore parse failure
    }
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }
  return res.json();
}

export const api = {
  health: () => fetch(`${API_BASE}/health`, { headers: authHeaders() }).then(handleResponse),
  corpusStats: () => fetch(`${API_BASE}/corpus/stats`, { headers: authHeaders() }).then(handleResponse),
  experimentsSummary: () =>
    fetch(`${API_BASE}/experiments/summary`, { headers: authHeaders() }).then(handleResponse),
  listAnalyses: (limit = 20) =>
    fetch(`${API_BASE}/analyses?limit=${limit}`, { headers: authHeaders() }).then(handleResponse),
  getAnalysis: (id) =>
    fetch(`${API_BASE}/analyses/${id}`, { headers: authHeaders() }).then(handleResponse),
  decompose: (payload) =>
    fetch(`${API_BASE}/stage1/decompose`, {
      method: 'POST',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
    }).then(handleResponse),
  extractIdeaPdf: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return fetch(`${API_BASE}/pipeline/extract-pdf`, {
      method: 'POST',
      headers: authHeaders(),
      body: formData,
    }).then(handleResponse);
  },
  runFullPipeline: (payload) =>
    fetch(`${API_BASE}/pipeline/analyze`, {
      method: 'POST',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
    }).then(handleResponse),
  pdfReportUrl: (analysisId) => {
    const base = `${API_BASE}/analyses/${analysisId}/report.pdf`;
    const token = getAccessToken();
    return token ? `${base}?token=${encodeURIComponent(token)}` : base;
  },
};
