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

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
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

  if (res.status === 204) return undefined as T;

  const body = await res.json();
  if (!res.ok) throw new ApiException(res.status, body.error);

  return body.data as T;
}