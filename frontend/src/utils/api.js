export const API_URL = '/api';

export async function apiCall(path, method = 'GET', body = null) {
  const r = await fetch(`${API_URL}${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : null,
  });
  if (!r.ok) {
    const m = await r.text().catch(() => r.statusText);
    throw new Error(`${method} ${path} → ${r.status}: ${m}`);
  }
  return r.json();
}
