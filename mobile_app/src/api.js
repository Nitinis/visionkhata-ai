const BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? 'http://localhost:8000' : '')
).trim().replace(/\/+$/, '')

export async function api(path, { method = 'GET', body, signal } = {}) {
  let res
  try {
    res = await fetch(BASE + path, {
      method, signal,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new Error('Cannot reach the VisionKhata server. Check your connection and try again.')
  }
  let data = {}
  try { data = await res.json() } catch { /* empty */ }
  if (!res.ok) throw new Error(data.message || data.detail || `Request failed (${res.status})`)
  return data
}

export const inr = (n) => '₹' + Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 })
