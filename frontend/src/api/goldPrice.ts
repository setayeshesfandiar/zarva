import { api } from "./client";
import { USE_MOCK_GOLD } from "./config";

export interface GoldPrice {
  id: number;
  price_per_gram_toman: string;
  reference_purity: number;
  effective_at: string;
}

const KEY = "mock_gold_prices";

const SEED: GoldPrice[] = [
  { id: 1, price_per_gram_toman: "7300000", reference_purity: 18, effective_at: "2026-11-12T06:20:00Z" },
  { id: 2, price_per_gram_toman: "7380000", reference_purity: 18, effective_at: "2026-11-13T06:00:00Z" },
  { id: 3, price_per_gram_toman: "7420000", reference_purity: 18, effective_at: "2026-11-13T10:40:00Z" },
  { id: 4, price_per_gram_toman: "7500000", reference_purity: 18, effective_at: "2026-11-14T06:10:00Z" },
];

function readMock(): GoldPrice[] {
  const raw = localStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as GoldPrice[]) : SEED;
}
export async function listGoldPrices(): Promise<GoldPrice[]> {
  if (USE_MOCK_GOLD) {
    return [...readMock()].sort((a, b) => b.effective_at.localeCompare(a.effective_at));
  }
  const list = await api<GoldRateApi[]>("/gold-rates/");
  return list
    .map(fromApi)
    .sort((a, b) => b.effective_at.localeCompare(a.effective_at));
}

export async function createGoldPrice(price: string): Promise<GoldPrice> {
  if (USE_MOCK_GOLD) {
    const list = readMock();
    const nextId = Math.max(...list.map((p) => p.id)) + 1;
    const item: GoldPrice = {
      id: nextId,
      price_per_gram_toman: price,
      reference_purity: 18,
      effective_at: new Date().toISOString(),
    };
    localStorage.setItem(KEY, JSON.stringify([...list, item]));
    return item;
  }
  const created = await api<GoldRateApi>("/gold-rates/", {
    method: "POST",
    body: JSON.stringify({
      rate_per_gram: price,
      karat: 18,
      effective_at: new Date().toISOString(),
    }),
  });
  return fromApi(created);
}

interface GoldRateApi {
  id: number;
  rate_per_gram: string;
  karat: number;
  effective_at: string;
}

function fromApi(r: GoldRateApi): GoldPrice {
  return {
    id: r.id,
    price_per_gram_toman: r.rate_per_gram,
    reference_purity: r.karat,
    effective_at: r.effective_at,
  };
}