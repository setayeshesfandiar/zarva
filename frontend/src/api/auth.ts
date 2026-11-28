import { api, ApiException } from "./client";
import { USE_MOCK } from "./config";

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: string;
  shop_id: number;
}

const MOCK_USER: User = {
  id: 1,
  username: "admin",
  full_name: "صاحب طلافروشی",
  role: "OWNER",
  shop_id: 1,
};

export async function login(username: string, password: string) {
  let data: { access: string; refresh: string; user: User };

  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 500));
    if (username !== "admin" || password !== "1234") {
      throw new ApiException(401, {
        code: "INVALID_CREDENTIALS",
        message: "Invalid credentials",
        details: {},
      });
    }
    data = { access: "mock-access", refresh: "mock-refresh", user: MOCK_USER };
  } else {
    data = await api<{ access: string; refresh: string; user: User }>(
      "/auth/login/",
      { method: "POST", body: JSON.stringify({ username, password }) }
    );
  }

  localStorage.setItem("access", data.access);
  localStorage.setItem("refresh", data.refresh);
  localStorage.setItem("user", JSON.stringify(data.user));
  return data.user;
}

export async function getMe(): Promise<User> {
  if (USE_MOCK) {
    const saved = localStorage.getItem("user");
    if (!localStorage.getItem("access") || !saved) {
      throw new ApiException(401, {
        code: "AUTHENTICATION_REQUIRED",
        message: "Authentication required",
        details: {},
      });
    }
    return JSON.parse(saved) as User;
  }
  return api<User>("/auth/me/");
}

export async function logout() {
  try {
    if (!USE_MOCK) {
      const refresh = localStorage.getItem("refresh");
      await api("/auth/logout/", {
        method: "POST",
        body: JSON.stringify({ refresh }),
      });
    }
  } finally {
    localStorage.removeItem("access");
    localStorage.removeItem("refresh");
    localStorage.removeItem("user");
  }
}