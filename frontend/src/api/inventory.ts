import { api } from "./client";
import { USE_MOCK } from "./config";

export type Category =
  | "NEW_GOLD"
  | "USED_GOLD"
  | "BROKEN_GOLD"
  | "MELTED_GOLD"
  | "COIN";

export type ItemStatus = "AVAILABLE" | "SOLD" | "RETURNED";

export const CATEGORY_LABEL: Record<Category, string> = {
  NEW_GOLD: "طلای نو",
  USED_GOLD: "دست دوم",
  BROKEN_GOLD: "شکسته",
  MELTED_GOLD: "آب‌شده",
  COIN: "سکه",
};

export interface InventoryItem {
  id: number;
  code: string;
  category: Category;
  weight_grams: string;
  carat: number;
  created_at: string;
  status: ItemStatus;
}

// نسخه‌ی ساده برای انتخاب قطعه در صفحه‌ی فروش
export interface StockItem {
  id: number;
  code: string;
  name: string;
  weight_grams: string;
  carat: number;
}

const KEY = "mock_inventory";

// داده‌ی نمونه‌ی Figma
const SEED: InventoryItem[] = [
  { id: 1, code: "ZR-0001", category: "NEW_GOLD", weight_grams: "3.500", carat: 18, created_at: "2026-11-14T09:40:00Z", status: "AVAILABLE" },
  { id: 2, code: "ZR-0002", category: "USED_GOLD", weight_grams: "8.100", carat: 18, created_at: "2026-11-13T09:40:00Z", status: "AVAILABLE" },
  { id: 3, code: "ZR-0003", category: "BROKEN_GOLD", weight_grams: "10.200", carat: 18, created_at: "2026-11-14T10:20:00Z", status: "AVAILABLE" },
  { id: 4, code: "ZR-0004", category: "COIN", weight_grams: "8.130", carat: 21, created_at: "2026-11-11T09:40:00Z", status: "SOLD" },
  { id: 5, code: "ZR-0005", category: "MELTED_GOLD", weight_grams: "25.000", carat: 24, created_at: "2026-11-10T09:40:00Z", status: "AVAILABLE" },
];

function read(): InventoryItem[] {
  const raw = localStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as InventoryItem[]) : SEED;
}

function write(list: InventoryItem[]) {
  localStorage.setItem(KEY, JSON.stringify(list));
}

// فقط Mock: خرید جدید یک قطعه به موجودی اضافه می‌کند
export function mockAddItem(category: string, weight: string, carat: number): InventoryItem {
  const list = read();
  const nextId = Math.max(...list.map((i) => i.id)) + 1;
  const item: InventoryItem = {
    id: nextId,
    code: "ZR-" + String(nextId).padStart(4, "0"),
    category: category as Category,
    weight_grams: weight,
    carat: carat,
    created_at: new Date().toISOString(),
    status: "AVAILABLE",
  };
  write([...list, item]);
  return item;
}

// فقط Mock: فروش جدید قطعه را «فروخته‌شده» می‌کند
export function mockMarkSold(id: number): void {
  write(read().map((i) => (i.id === id ? { ...i, status: "SOLD" as ItemStatus } : i)));
}

export async function listInventory(): Promise<InventoryItem[]> {
  if (!USE_MOCK) {
    // GET /products/ در قرارداد شناسه‌ی قطعه، تاریخ ثبت و وضعیت ندارد
    // و مدل «قطعه‌ی تکی یا موجودی گروهی» هنوز نهایی نیست (BD-15)
    throw new Error("INVENTORY_LIST_NOT_READY");
  }
  return [...read()].sort((a, b) => a.id - b.id);
}

interface ProductApi {
  id: number;
  name: string;
  purity: number;
  weight_grams: string;
}

export async function listAvailableItems(): Promise<StockItem[]> {
  if (USE_MOCK) {
    return read()
      .filter((i) => i.status === "AVAILABLE")
      .map((i) => ({
        id: i.id,
        code: i.code,
        name: CATEGORY_LABEL[i.category],
        weight_grams: i.weight_grams,
        carat: i.carat,
      }));
  }
  const list = await api<ProductApi[]>("/products/?page_size=100");
  return list.map((p) => ({
    id: p.id,
    code: "#" + p.id,
    name: p.name,
    weight_grams: p.weight_grams,
    carat: Math.round((p.purity * 24) / 1000),
  }));
}