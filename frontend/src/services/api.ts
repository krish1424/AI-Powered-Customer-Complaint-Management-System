const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
export type Analysis = any; export type Complaint = any;
async function request(path: string, options: RequestInit = {}) { const response = await fetch(`${API}${path}`, { headers: { 'Content-Type': 'application/json', ...(options.headers || {}) }, ...options }); if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || 'Request failed'); return response.status === 204 ? null : response.json(); }
export const api = {
  analyzeText: (text: string) => request('/api/complaints/analyze-text', { method: 'POST', body: JSON.stringify({ text }) }),
  analyzeFile: async (file: File) => { const body = new FormData(); body.append('file', file); const response = await fetch(`${API}/api/complaints/analyze-file`, { method: 'POST', body }); if (!response.ok) throw new Error((await response.json()).detail); return response.json(); },
  save: (payload: any) => request('/api/complaints', { method: 'POST', body: JSON.stringify(payload) }),
  list: () => request('/api/complaints'),
  get: (id: string) => request(`/api/complaints/${id}`),
  reanalyze: (id: string) => request(`/api/complaints/${id}/reanalyze`, { method: 'POST' }),
  chat: (id: string, question: string) => request(`/api/complaints/${id}/chat`, { method: 'POST', body: JSON.stringify({ question }) }),
  stats: () => request('/api/dashboard/stats')
};
