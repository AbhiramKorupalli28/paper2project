const rawBase = (import.meta.env.VITE_API_BASE || import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');
const API_BASE = rawBase ? (rawBase.endsWith('/api') ? rawBase : `${rawBase}/api`) : '/api';

async function handleResponse(res) {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => fetch(`${API_BASE}/health`).then(handleResponse),
  corpusStats: () => fetch(`${API_BASE}/corpus/stats`).then(handleResponse),
  experimentsSummary: () => fetch(`${API_BASE}/experiments/summary`).then(handleResponse),
  listAnalyses: (limit = 20) => fetch(`${API_BASE}/analyses?limit=${limit}`).then(handleResponse),
  getAnalysis: (id) => fetch(`${API_BASE}/analyses/${id}`).then(handleResponse),
  decompose: (payload) =>
    fetch(`${API_BASE}/stage1/decompose`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then(handleResponse),
  extractIdeaPdf: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return fetch(`${API_BASE}/pipeline/extract-pdf`, {
      method: 'POST',
      body: formData,
    }).then(handleResponse);
  },
  runFullPipeline: (payload) =>
    fetch(`${API_BASE}/pipeline/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then(handleResponse),
  pdfReportUrl: (analysisId) => `${API_BASE}/analyses/${analysisId}/report.pdf`,
};
