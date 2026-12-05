import { api } from "./client";
import { USE_MOCK } from "./config";
import { mockAddItem } from "./inventory";

// مقدارهای دقیق category باید با بک‌اند هماهنگ شود (قرارداد فقط NEW_GOLD و USED_GOLD را نشان می‌دهد)
export const CATEGORIES = [
  { value: "NEW_GOLD", label: "طلای نو" },
  { value: "USED_GOLD", label: "طلای دست دوم" },
  { value: "BROKEN_GOLD", label: "طلای شکسته" },
  { value: "MELTED_GOLD", label: "طلای آب‌شده" },
  { value: "COIN", label: "سکه" },
];

export interface PurchaseInput {
  partyId: number;
  partyName: string;
  category: string;
  categoryLabel: string;
  carat: number;
  weight: string;
  goldPrice: string;
  paid: string;
  total: string; // فقط برای Mock
  idempotencyKey: string;
}

export interface PurchaseResult {
  id: number;
  invoice_number: string;
  grand_total_toman: string;
}

export async function createPurchase(input: PurchaseInput): Promise<PurchaseResult> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 600));

    // قطعه‌ی خریداری‌شده به موجودی اضافه می‌شود
    mockAddItem(input.category, input.weight, input.carat);

    // خریدها در همان فهرست فاکتورهای Mock ذخیره می‌شوند
    const list = JSON.parse(localStorage.getItem("mock_sales") ?? "[]");
    const id = list.length + 1001;
    const result: PurchaseResult = {
      id,
      invoice_number: "PUR-" + String(id).padStart(6, "0"),
      grand_total_toman: input.total,
    };
    list.push({
      ...result,
      kind: "PURCHASE",
      party_name: input.partyName,
      received_toman: input.paid,
      created_at: new Date().toISOString(),
      description: input.categoryLabel,
      weight: input.weight,
      carat: input.carat,
      gold_price: input.goldPrice,
    });
    localStorage.setItem("mock_sales", JSON.stringify(list));
    return result;
  }

  const today = new Date().toISOString().slice(0, 10);
  const purity = Math.round((input.carat * 1000) / 24);

  const draft = await api<{ id: number }>("/purchases/", {
    method: "POST",
    body: JSON.stringify({
      party_id: input.partyId,
      invoice_date: today,
      items: [
        {
          description: input.categoryLabel,
          category: input.category,
          purity: purity,
          weight_grams: input.weight,
          quantity: 1,
          gold_price_per_gram_toman: input.goldPrice,
          reference_purity: 750,
          ownership_type: "SHOP_OWNED",
        },
      ],
      notes: "",
    }),
  });

  const done = await api<PurchaseResult>("/purchases/" + draft.id + "/finalize/", {
    method: "POST",
    headers: { "Idempotency-Key": input.idempotencyKey + "-finalize" },
    body: JSON.stringify({ confirm: true }),
  });

  if (Number(input.paid) > 0) {
    await api("/payments/", {
      method: "POST",
      headers: { "Idempotency-Key": input.idempotencyKey + "-payment" },
      body: JSON.stringify({
        party_id: input.partyId,
        invoice_id: draft.id,
        payment_type: "MONEY",
        direction: "PAID",
        amount_toman: input.paid,
        payment_method: "CASH",
        payment_date: today,
      }),
    });
  }
  return done;
}