const BASE_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api/v1";

export interface ApiError {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

function normalizeApiError(body: unknown, status: number): ApiError {
  const payload = body && typeof body === "object" ? body as Record<string, unknown> : {};
  const raw = payload.error;
  const fallbackCode = status === 401 ? "AUTHENTICATION_REQUIRED"
    : status === 403 ? "PERMISSION_DENIED"
    : status === 429 ? "RATE_LIMITED"
    : status >= 500 ? "INTERNAL_ERROR" : "API_ERROR";

  if (raw && typeof raw === "object" && !Array.isArray(raw)) {
    const value = raw as Record<string, unknown>;
    return {
      code: typeof value.code === "string" ? value.code : fallbackCode,
      message: typeof value.message === "string" ? value.message
        : "درخواست قابل انجام نیست.",
      details: value.details && typeof value.details === "object" && !Array.isArray(value.details)
        ? value.details as Record<string, unknown> : {},
    };
  }

  if (typeof raw === "string") {
    return { code: fallbackCode, message: raw, details: {} };
  }
  if (typeof payload.detail === "string") {
    return { code: fallbackCode, message: payload.detail, details: {} };
  }
  if (status >= 500) {
    return { code: "INTERNAL_ERROR", message: "خطای سرور. دوباره تلاش کنید.", details: {} };
  }
  return {
    code: status === 400 ? "VALIDATION_ERROR" : fallbackCode,
    message: status === 400 ? "اطلاعات واردشده معتبر نیست." : "درخواست قابل انجام نیست.",
    details: payload,
  };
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

function getCookie(name: string): string | null {
  const prefix = name + "=";
  const item = document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : null;
}

let csrfTokenCache: string | null = null;

async function getCsrfToken(): Promise<string | null> {
  const cookieToken = getCookie("csrftoken");
  if (cookieToken) {
    csrfTokenCache = cookieToken;
    return cookieToken;
  }
  if (csrfTokenCache) return csrfTokenCache;

  try {
    const res = await fetch(BASE_URL + "/auth/csrf/", {
      method: "GET",
      credentials: "include",
    });
    if (!res.ok) return null;
    const body = await res.json();
    csrfTokenCache = body?.data?.csrfToken ?? null;
    return csrfTokenCache;
  } catch {
    return null;
  }
}

async function addCsrfHeader(headers: Headers, method: string) {
  if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method.toUpperCase())) {
    const csrf = await getCsrfToken();
    if (csrf) headers.set("X-CSRFToken", csrf);
  }
}

// If concurrent requests expire together, refresh only once.
let refreshing: Promise<boolean> | null = null;

async function doRefresh(): Promise<boolean> {
  try {
    const headers = new Headers({ "Content-Type": "application/json" });
    await addCsrfHeader(headers, "POST");
    const res = await fetch(BASE_URL + "/auth/refresh/", {
      method: "POST",
      headers,
      body: JSON.stringify({}),
      credentials: "include",
    });
    return res.ok;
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
  // Remove legacy bearer tokens from older app versions.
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
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const method = options.method ?? "GET";
  await addCsrfHeader(headers, method);

  let res: Response;
  try {
    res = await fetch(BASE_URL + path, {
      ...options,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiException(0, {
      code: "NETWORK_ERROR",
      message: "اتصال به سرور برقرار نشد.",
      details: {},
    });
  }

  const skipRefresh =
    path === "/auth/login/" ||
    path === "/auth/register/" ||
    path === "/auth/refresh/" ||
    path === "/auth/csrf/";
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
    throw new ApiException(res.status, normalizeApiError(body, res.status));
  }
  return body.data as T;
}
