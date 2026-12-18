import { api } from "./client";
import { USE_MOCK_SETTING as USE_MOCK } from "./config";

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

interface PricingSettingsApi {
  default_karat: number;
  default_wage_percent: string;
}

export async function getSettings(): Promise<ShopSettings> {
  if (!USE_MOCK) {
    const p = await api<PricingSettingsApi>("/pricing/settings/");
    // اطلاعات مغازه هنوز endpoint ندارد و فقط در مرورگر ذخیره می‌شود
    const local = readStored() ?? SEED;
    const merged: ShopSettings = {
      ...local,
      default_carat: p.default_karat,
      default_wage_percent: p.default_wage_percent,
    };
    localStorage.setItem(KEY, JSON.stringify(merged));
    return merged;
  }
  const s = readStored();
  return s ? s : SEED;
}

export async function saveSettings(s: ShopSettings): Promise<void> {
  if (!USE_MOCK) {
    await api("/pricing/settings/", {
      method: "PATCH",
      body: JSON.stringify({
        default_karat: s.default_carat,
        default_wage_percent: s.default_wage_percent,
      }),
    });
    localStorage.setItem(KEY, JSON.stringify(s));
    return;
  }
  await new Promise((r) => setTimeout(r, 400));
  localStorage.setItem(KEY, JSON.stringify(s));
}