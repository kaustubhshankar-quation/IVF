const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function authHeaders() {
  const token = localStorage.getItem("ivf_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handle(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data.detail || data.message || res.statusText;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

export async function login(username, password) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await handle(res);
  localStorage.setItem("ivf_token", data.token);
  localStorage.setItem("ivf_username", data.username);
  return data;
}

export function logout() {
  localStorage.removeItem("ivf_token");
  localStorage.removeItem("ivf_username");
}

export function currentUser() {
  return localStorage.getItem("ivf_username");
}

export function isLoggedIn() {
  return Boolean(localStorage.getItem("ivf_token"));
}

export async function listPatients() {
  return handle(
    await fetch(`${API_BASE}/patients`, { headers: { ...authHeaders() } })
  );
}

export async function createPatient(patient_id) {
  return handle(
    await fetch(`${API_BASE}/patients`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({ patient_id: patient_id || null }),
    })
  );
}

export async function getPatient(patient_id) {
  return handle(
    await fetch(`${API_BASE}/patients/${encodeURIComponent(patient_id)}`, {
      headers: { ...authHeaders() },
    })
  );
}

export async function predictVisit1(payload) {
  return handle(
    await fetch(`${API_BASE}/predict/visit1`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify(payload),
    })
  );
}

export async function predictVisitN(payload) {
  return handle(
    await fetch(`${API_BASE}/predict/visit-n`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify(payload),
    })
  );
}

export async function health() {
  const res = await fetch(`${API_BASE}/health`);
  return handle(res);
}

export function exportCsvUrl(patient_id) {
  return `${API_BASE}/patients/${encodeURIComponent(patient_id)}/export-csv`;
}

export async function downloadCsv(patient_id) {
  const res = await fetch(exportCsvUrl(patient_id), { headers: { ...authHeaders() } });
  if (!res.ok) throw new Error("CSV export failed");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${patient_id}_history.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
