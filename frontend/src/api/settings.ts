import { USE_MOCK } from "./config";

// فیلدها از جدول Shop در ERD
export interface ShopSettings {
  shop_name: string;
  phone: string;
  owner_name: string;
  address: string;
  default_carat: number;
  default_wage_percent: string;
}

const KEY = "mock_settings";

const SEED: ShopSettings = {
  shop_name: "نام مغازه",
  phone: "02100000000",
  owner_name: "نام و نام خانوادگی",
  address: "آدرس مغازه",
  default_carat: 18,
  default_wage_percent: "7",
};

function readStored(): ShopSettings | null {
  const raw = localStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as ShopSettings) : null;
}

// پیش‌فرض‌هایی که فرم‌های فروش و خرید می‌خوانند
export function defaultCarat(): string {
  const s = readStored();
  return s ? String(s.default_carat) : "18";
}

export function defaultWage(): string {
  const s = readStored();
  return s ? s.default_wage_percent : "7";
}

export async function getSettings(): Promise<ShopSettings> {
  if (!USE_MOCK) {
    // در API_CONTRACT هنوز Endpoint تنظیمات مغازه تعریف نشده
    throw new Error("SETTINGS_NOT_READY");
  }
  const s = readStored();
  return s ? s : SEED;
}

export async function saveSettings(s: ShopSettings): Promise<void> {
  if (!USE_MOCK) {
    throw new Error("SETTINGS_NOT_READY");
  }
  await new Promise((r) => setTimeout(r, 400));
  localStorage.setItem(KEY, JSON.stringify(s));
}