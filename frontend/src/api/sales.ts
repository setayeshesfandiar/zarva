import { api } from "./client";
import { localDate } from "./closing";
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
  previewTotal: string;
  idempotencyKey: string;
}

export interface SaleResult {
  id: number;
  invoice_number: string;
  grand_total_toman: string;
  paymentWarning?: boolean;
}

export interface SalePreviewApi {
  totals: {
    subtotal: string;
    wage_total: string;
    profit_total: string;
    tax_total: string;
    total_amount: string;
  };
}

interface InvoiceApi {
  id: number;
  invoice_number: string;
  total_amount: string;
}

export async function previewSale(input: {
  productId: number;
  weight: string;
  wagePercent: string;
}): Promise<SalePreviewApi> {
  return api<SalePreviewApi>("/invoices/preview/", {
    method: "POST",
    body: JSON.stringify({
      invoice_type: "SALE",
      invoice_date: localDate(),
      items: [
        {
          product_id: input.productId,
          quantity: 1,
          weight_grams: input.weight,
          wage_percent: input.wagePercent,
        },
      ],
    }),
  });
}

export async function createSale(input: SaleInput): Promise<SaleResult> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 600));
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

  const draft = await api<InvoiceApi>("/invoices/", {
    method: "POST",
    body: JSON.stringify({
      invoice_type: "SALE",
      invoice_date: localDate(),
      party_id: input.partyId,
      items: [
        {
          product_id: input.productId,
          quantity: 1,
          weight_grams: input.weight,
          wage_percent: input.wagePercent,
          description: input.description,
        },
      ],
    }),
  });

  const done = await api<InvoiceApi>("/invoices/" + draft.id + "/finalize/", {
    method: "POST",
  });

  let paymentWarning = false;
  if (Number(input.received) > 0) {
    try {
      await api("/payments/", {
        method: "POST",
        headers: { "Idempotency-Key": input.idempotencyKey + "-payment" },
        body: JSON.stringify({
          party_id: input.partyId,
          invoice_id: draft.id,
          method: "MONEY",
          direction: "RECEIVED",
          amount_money: input.received,
          payment_method: "CASH",
          idempotency_key: input.idempotencyKey + "-payment",
        }),
      });
    } catch {
      // The invoice is already finalized; do not make the user repeat the sale.
      paymentWarning = true;
    }
  }

  return {
    id: done.id,
    invoice_number: done.invoice_number,
    grand_total_toman: done.total_amount,
    paymentWarning,
  };
}
