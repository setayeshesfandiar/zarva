import { api, ApiException } from "./client";
import { USE_MOCK_AUTH } from "./config";

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: string;
  shop_id: number;
}

export interface RegisterInput {
  username: string;
  password: string;
  password_confirm: string;
  full_name: string;
  shop_name: string;
  phone: string;
  address: string;
}

interface Session {
  access: string;
  refresh: string;
  user: User;
}

const MOCK_USER: User = {
  id: 1,
  username: "admin",
  full_name: "صاحب طلافروشی",
  role: "OWNER",
  shop_id: 1,
};

function saveSession(s: Session) {
  localStorage.setItem("access", s.access);
  localStorage.setItem("refresh", s.refresh);
  localStorage.setItem("user", JSON.stringify(s.user));
}

// توکن قدیمی یا منقضی نباید همراه درخواست ورود و ثبت‌نام برود
function dropTokens() {
  localStorage.removeItem("access");
  localStorage.removeItem("refresh");
  localStorage.removeItem("user");
}

export async function login(username: string, password: string) {
  dropTokens();
  let data: Session;

  if (USE_MOCK_AUTH) {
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
    data = await api<Session>("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  }

  saveSession(data);
  return data.user;
}

export async function register(input: RegisterInput) {
  dropTokens();
  let data: Session;

  if (USE_MOCK_AUTH) {
    await new Promise((r) => setTimeout(r, 600));
    data = {
      access: "mock-access",
      refresh: "mock-refresh",
      user: {
        id: 2,
        username: input.username,
        full_name: input.full_name,
        role: "OWNER",
        shop_id: 2,
      },
    };
  } else {
    data = await api<Session>("/auth/register/", {
      method: "POST",
      body: JSON.stringify(input),
    });
  }

  saveSession(data);
  return data.user;
}

export async function getMe(): Promise<User> {
  if (USE_MOCK_AUTH) {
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
    if (!USE_MOCK_AUTH) {
      const refresh = localStorage.getItem("refresh");
      await api("/auth/logout/", {
        method: "POST",
        body: JSON.stringify({ refresh }),
      });
    }
  } finally {
    dropTokens();
  }
}