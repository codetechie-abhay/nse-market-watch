const TOKEN_STORAGE_KEY = "nse_upstox_access_token";
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

function apiUrl(path) {
  return `${API_BASE}${path}`;
}

export function getSavedToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function saveTokenLocal(token) {
  if (token && token.trim()) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token.trim());
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export async function apiFetch(path, options = {}) {
  const token = getSavedToken();
  const headers = {
    ...(options.headers || {}),
  };
  if (token) {
    headers["X-Upstox-Token"] = token;
  }
  const resp = await fetch(apiUrl(path), { ...options, headers });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      if (err.detail) msg = err.detail;
    } catch {
      // keep default message
    }
    throw new Error(msg);
  }
  return resp.json();
}

export async function downloadCsv(path, filename) {
  const token = getSavedToken();
  const headers = token ? { "X-Upstox-Token": token } : {};
  const resp = await fetch(apiUrl(path), { headers });
  if (!resp.ok) {
    throw new Error(`CSV download failed (${resp.status})`);
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function formatIndianNumber(val, decimals = 0) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "-";
  return Number(val).toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatCompactVolume(vol) {
  const n = Number(vol || 0);
  if (n >= 10_000_000) return `${(n / 10_000_000).toFixed(2)} Cr`;
  if (n >= 100_000) return `${(n / 100_000).toFixed(2)} L`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(2)} K`;
  return String(n);
}
