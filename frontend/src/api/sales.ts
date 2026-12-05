import { api } from "./client";
import { USE_MOCK } from "./config";
import { mockMarkSold } from "./inventory";

export interface SaleInput {
  partyId: number;
  partyName: string;
  productId: number;
  description: string;
  carat: number;
  weight: string;
  wagePercent: string;
  goldPrice: string;
  received: string;
  previewTotal: string; // فقط برای Mock
  idempotencyKey: string;
}

export interface SaleResult {
  id: number;
  invoice_number: string;
  grand_total_toman: string;
}

export async function createSale(input: SaleInput): Promise<SaleResult> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 600));

    // قطعه‌ی فروخته‌شده در موجودی «فروخته‌شده» می‌شود
    mockMarkSold(input.productId);

    const list = JSON.parse(localStorage.getItem("mock_sales") ?? "[]");
    const id = list.length + 1001;
    const result: SaleResult = {
      id,
      invoice_number: "SAL-" + String(id).padStart(6, "0"),
      grand_total_toman: input.previewTotal,
    };
    list.push({
      ...result,
      kind: "SALE",
      party_name: input.partyName,
      received_toman: input.received,
      created_at: new Date().toISOString(),
      description: input.description,
      weight: input.weight,
      carat: input.carat,
      gold_price: input.goldPrice,
    });
    localStorage.setItem("mock_sales", JSON.stringify(list));
    return result;
  }

  const today = new Date().toISOString().slice(0, 10);
  const purity = Math.round((input.carat * 1000) / 24);

  const draft = await api<{ id: number }>("/sales/", {
    method: "POST",
    body: JSON.stringify({
      party_id: input.partyId,
      invoice_date: today,
      items: [
        {
          product_id: input.productId,
          description: input.description,
          purity: purity,
          weight_grams: input.weight,
          quantity: 1,
          wage_percent: input.wagePercent,
        },
      ],
      pricing_snapshot: {
        gold_price_per_gram_toman: input.goldPrice,
        reference_purity: 750,
      },
    }),
  });

  const done = await api<SaleResult>("/sales/" + draft.id + "/finalize/", {
    method: "POST",
    headers: { "Idempotency-Key": input.idempotencyKey + "-finalize" },
    body: JSON.stringify({ confirm: true }),
  });

  if (Number(input.received) > 0) {
    await api("/payments/", {
      method: "POST",
      headers: { "Idempotency-Key": input.idempotencyKey + "-payment" },
      body: JSON.stringify({
        party_id: input.partyId,
        invoice_id: draft.id,
        payment_type: "MONEY",
        direction: "RECEIVED",
        amount_toman: input.received,
        payment_method: "CASH",
        payment_date: today,
      }),
    });
  }
  return done;
}