const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const TOKEN_STORAGE_KEY = "msbt_access_token";

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // Ignore storage quota errors in restricted browsing contexts.
  }
}

export function clearStoredToken() {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage access errors.
  }
}

function extractErrorMessage(data, status) {
  if (data && typeof data.detail === "string") {
    return data.detail;
  }
  if (data && Array.isArray(data.detail) && data.detail.length > 0) {
    const first = data.detail[0];
    if (first && typeof first.msg === "string") {
      return first.msg.replace(/^Value error,\s*/i, "");
    }
  }
  if (status === 401) {
    return "Your session is invalid or has expired. Please sign in again.";
  }
  if (status >= 500) {
    return "The authentication server encountered an error. Please try again.";
  }
  return "Request failed. Please check your details and try again.";
}

async function request(path, { method = "GET", body, token } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    const err = new Error(
      "Cannot reach the Python authentication backend. Make sure the FastAPI server is running on port 8000."
    );
    err.status = 0;
    throw err;
  }

  let data = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    data = await response.json().catch(() => null);
  }

  if (!response.ok) {
    const err = new Error(extractErrorMessage(data, response.status));
    err.status = response.status;
    err.payload = data;
    throw err;
  }

  return data;
}

export function signupUser({
  fullName,
  email,
  password,
}) {
  return request("/api/auth/signup", {
    method: "POST",
    body: {
      full_name: fullName,
      email,
      password,
    },
  });
}

export function loginUser({ email, password }) {
  return request("/api/auth/login", {
    method: "POST",
    body: { email, password },
  });
}

export function fetchCurrentUser(token) {
  return request("/api/auth/me", {
    method: "GET",
    token,
  });
}

export function logoutUser(token) {
  return request("/api/auth/logout", {
    method: "POST",
    token,
  });
}

export function fetchAiStatus(token) {
  return request("/api/system/ai-status", {
    method: "GET",
    token,
  });
}

export function fetchUserWorkspace(token) {
  return request("/api/user/workspace", {
    method: "GET",
    token,
  });
}

export function updatePreferredLanguage(token, preferredLanguage) {
  return request("/api/user/language", {
    method: "PATCH",
    token,
    body: { preferred_language: preferredLanguage },
  });
}

export function fetchAdminOverview(token) {
  return request("/api/admin/overview", {
    method: "GET",
    token,
  });
}

export function updateUserRole(token, userId, role) {
  return request(`/api/admin/users/${encodeURIComponent(userId)}/role`, {
    method: "PATCH",
    token,
    body: { role },
  });
}

export function decodeJwtPayload(token) {
  if (!token || typeof token !== "string") return null;
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  try {
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const json = atob(padded);
    return JSON.parse(json);
  } catch {
    return null;
  }
}
