import { api } from "./client";
import { USE_MOCK_SETTING as USE_MOCK } from "./config";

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

interface ShopApi {
  name: string;
  phone: string;
  owner_name: string;
  address: string;
}

export async function getSettings(): Promise<ShopSettings> {
  if (USE_MOCK) return readStored() ?? SEED;

  const [shop, pricing] = await Promise.all([
    api<ShopApi>("/shop/"),
    api<PricingSettingsApi>("/pricing/settings/"),
  ]);
  const result: ShopSettings = {
    shop_name: shop.name,
    phone: shop.phone ?? "",
    owner_name: shop.owner_name ?? "",
    address: shop.address ?? "",
    default_carat: pricing.default_karat,
    default_wage_percent: pricing.default_wage_percent,
  };
  localStorage.setItem(KEY, JSON.stringify(result));
  return result;
}

export async function saveSettings(s: ShopSettings): Promise<void> {
  if (USE_MOCK) {
    localStorage.setItem(KEY, JSON.stringify(s));
    return;
  }
  await Promise.all([
    api("/shop/", {
      method: "PATCH",
      body: JSON.stringify({
        name: s.shop_name,
        phone: s.phone,
        owner_name: s.owner_name,
        address: s.address,
      }),
    }),
    api("/pricing/settings/", {
      method: "PATCH",
      body: JSON.stringify({
        default_karat: s.default_carat,
        default_wage_percent: s.default_wage_percent,
      }),
    }),
  ]);
  localStorage.setItem(KEY, JSON.stringify(s));
}
