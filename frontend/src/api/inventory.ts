import { api, ApiException } from "./client";
import {USE_MOCK_INVENTORY as USE_MOCK } from "./config";

export type Category =
  | "NEW_GOLD"
  | "USED_GOLD"
  | "BROKEN_GOLD"
  | "MELTED_GOLD"
  | "COIN"
  | "BULLION"
  | "OTHER";

export type ItemStatus = "AVAILABLE" | "SOLD" | "RETURNED";

export const CATEGORY_LABEL: Record<Category, string> = {
  NEW_GOLD: "طلای نو",
  USED_GOLD: "دست دوم",
  BROKEN_GOLD: "شکسته",
  MELTED_GOLD: "آب‌شده",
  COIN: "سکه",
  BULLION: "شمش",
  OTHER:"سایر" ,
};

export interface InventoryItem {
  id: number;
  code: string;
  category: Category;
  weight_grams: string;
  carat: number;
  created_at: string;
  status: ItemStatus;
  purchase_invoice?: string; // شماره‌ی فاکتور خرید (اگر معلوم باشد)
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
  { id: 1, code: "ZR-0001", category: "NEW_GOLD", weight_grams: "3.500", carat: 18, created_at: "2026-11-14T09:40:00Z", status: "AVAILABLE", purchase_invoice: "PUR-001023" },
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

function notFound(): ApiException {
  return new ApiException(404, {
    code: "RESOURCE_NOT_FOUND",
    message: "Not found",
    details: {},
  });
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

// شناسه‌ی مبهم QR (طبق نمونه‌ی API_CONTRACT: ZARVA-ITEM-000001)
export function qrIdFor(item: InventoryItem): string {
  return "ZARVA-ITEM-" + String(item.id).padStart(6, "0");
}

export async function listInventory(): Promise<InventoryItem[]> {
  if (!USE_MOCK) {
    const list = await api<ProductApi[]>("/products/?page_size=100");
    return list.map(fromProduct).sort((a, b) => a.id - b.id);
  }
  return [...read()].sort((a, b) => a.id - b.id);
}

export async function getInventoryItem(id: number): Promise<InventoryItem> {
  if (!USE_MOCK) {
    return fromProduct(await api<ProductApi>("/products/" + id + "/"));
  }
  const found = read().find((i) => i.id === id);
  if (!found) throw notFound();
  return found;
}

export async function findItemByQr(qrId: string): Promise<InventoryItem> {
  if (!USE_MOCK) {
    // موقت: شناسه QR از شناسه محصول ساخته می‌شود و دسترسی را بک‌اند کنترل می‌کند
    const m = /^ZARVA-ITEM-([0-9]{6})$/.exec(qrId);
    if (!m) throw notFound();
    return getInventoryItem(Number(m[1]));
  }
  const m = /^ZARVA-ITEM-([0-9]{6})$/.exec(qrId);
  if (!m) throw notFound();
  const found = read().find((i) => i.id === Number(m[1]));
  if (!found) throw notFound();
  return found;
}

interface ProductApi {
  id: number;
  name: string;
  category: Category;
  purity: number;
  weight_grams: string;
  quantity: number;
  available_quantity: number;
  created_at: string;
}

function fromProduct(p: ProductApi): InventoryItem {
  return {
    id: p.id,
    code: "#" + p.id,
    category: p.category,
    weight_grams: p.weight_grams,
    carat: Math.round((p.purity * 24) / 1000),
    created_at: p.created_at,
    status: p.available_quantity > 0 ? "AVAILABLE" : "SOLD",
  };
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
  return list
    .filter((p: ProductApi) => p.available_quantity > 0)
    .map((p: ProductApi) => ({
      id: p.id,
      code: "#" + p.id,
      name: p.name,
      weight_grams: p.weight_grams,
      carat: Math.round((p.purity * 24) / 1000),
    }));
}

export const MOVEMENT_LABEL: Record<string, string> = {
  OPENING_BALANCE: "ثبت قطعه در موجودی",
  PURCHASE: "خرید",
  SALE: "فروش",
  RETURN: "مرجوعی",
  EXCHANGE: "تعویض",
  ADJUSTMENT: "اصلاح موجودی",
  REVERSAL: "ابطال فاکتور",
};

export interface ItemEvent {
  id: number;
  type: string;
  reason: string;
  created_at: string;
}

interface MovementApi {
  id: number;
  movement_type: string;
  reason: string;
  created_at: string;
}

export async function listItemEvents(productId: number): Promise<ItemEvent[]> {
  if (USE_MOCK) return [];
  const list = await api<MovementApi[]>(
    "/inventory/movements/?product_id=" + productId + "&page_size=100"
  );
  return list
    .map((m) => ({
      id: m.id,
      type: m.movement_type,
      reason: m.reason,
      created_at: m.created_at,
    }))
    .sort((a, b) => a.created_at.localeCompare(b.created_at));
}