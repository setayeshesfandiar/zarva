const BASE_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api/v1";

export interface ApiError {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

export class ApiException extends Error {
  status: number;
  error: ApiError;

  constructor(status: number, error: ApiError) {
    super(error.message);
    this.status = status;
    this.error = error;
  }
}

// اگر چند درخواست هم‌زمان ۴۰۱ بگیرند، فقط یک بار refresh می‌زنیم
let refreshing: Promise<boolean> | null = null;

async function doRefresh(): Promise<boolean> {
  const refresh = localStorage.getItem("refresh");
  if (!refresh) return false;
  try {
    const res = await fetch(BASE_URL + "/auth/refresh/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!res.ok) return false;
    const body = await res.json();
    localStorage.setItem("access", body.data.access);
    if (body.data.refresh) {
      localStorage.setItem("refresh", body.data.refresh);
    }
    return true;
  } catch {
    return false;
  }
}

function refreshOnce(): Promise<boolean> {
  if (refreshing === null) {
    refreshing = doRefresh().finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}

function clearSession() {
  localStorage.removeItem("access");
  localStorage.removeItem("refresh");
  localStorage.removeItem("user");
  localStorage.removeItem("mock_settings");
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
  retried = false
): Promise<T> {
  const token = localStorage.getItem("access");

  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", "Bearer " + token);
  }

  let res: Response;
  try {
    res = await fetch(BASE_URL + path, { ...options, headers });
  } catch {
    throw new ApiException(0, {
      code: "NETWORK_ERROR",
      message: "اتصال به سرور برقرار نشد.",
      details: {},
    });
  }

  // توکن منقضی شده: یک بار تازه می‌کنیم و همان درخواست را تکرار می‌کنیم
  const skipRefresh =
    path === "/auth/login/" ||
    path === "/auth/register/" ||
    path === "/auth/refresh/";
  if (res.status === 401 && !retried && !skipRefresh) {
    const ok = await refreshOnce();
    if (ok) return api<T>(path, options, true);
    clearSession();
    window.location.href = "/login";
    throw new ApiException(401, {
      code: "TOKEN_EXPIRED",
      message: "Session expired",
      details: {},
    });
  }

  if (res.status === 204) return undefined as T;

  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err =
      body && body.error
        ? body.error
        : { code: "INTERNAL_ERROR", message: "Server error", details: {} };
    throw new ApiException(res.status, err);
  }
  return body.data as T;
}
