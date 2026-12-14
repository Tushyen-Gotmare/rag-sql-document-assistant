const BASE = import.meta.env.VITE_BACKEND_URL || "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json();
}

export const api = {
  health: () => request("/health"),
  count: () => request("/index/count"),
  indexStatus: () => request("/index/status"),
  startIndex: () => request("/index", { method: "POST" }),
  query: (question) =>
    request("/query", { method: "POST", body: JSON.stringify({ question }) }),
};