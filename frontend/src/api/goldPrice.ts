import { api } from "./client";
import { USE_MOCK } from "./config";

export interface GoldPrice {
  id: number;
  price_per_gram_toman: string;
  reference_purity: number;
  effective_at: string;
}

const KEY = "mock_gold_prices";

const SEED: GoldPrice[] = [
  { id: 1, price_per_gram_toman: "7300000", reference_purity: 750, effective_at: "2026-11-12T06:20:00Z" },
  { id: 2, price_per_gram_toman: "7380000", reference_purity: 750, effective_at: "2026-11-13T06:00:00Z" },
  { id: 3, price_per_gram_toman: "7420000", reference_purity: 750, effective_at: "2026-11-13T10:40:00Z" },
  { id: 4, price_per_gram_toman: "7500000", reference_purity: 750, effective_at: "2026-11-14T06:10:00Z" },
];

function readMock(): GoldPrice[] {
  const raw = localStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as GoldPrice[]) : SEED;
}

// توجه: این Endpoint هنوز در API_CONTRACT نیست (پیشنهادی در API_EXAMPLES بخش ۱۵)
export async function listGoldPrices(): Promise<GoldPrice[]> {
  if (USE_MOCK) {
    return [...readMock()].sort((a, b) => b.effective_at.localeCompare(a.effective_at));
  }
  return api<GoldPrice[]>("/gold-prices/");
}

export async function createGoldPrice(price: string): Promise<GoldPrice> {
  if (USE_MOCK) {
    const list = readMock();
    const nextId = Math.max(...list.map((p) => p.id)) + 1;
    const item: GoldPrice = {
      id: nextId,
      price_per_gram_toman: price,
      reference_purity: 750,
      effective_at: new Date().toISOString(),
    };
    localStorage.setItem(KEY, JSON.stringify([...list, item]));
    return item;
  }
  return api<GoldPrice>("/gold-prices/", {
    method: "POST",
    body: JSON.stringify({
      price_per_gram_toman: price,
      reference_purity: 750,
      effective_at: new Date().toISOString(),
    }),
  });
}