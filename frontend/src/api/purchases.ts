import { api } from "./client";
import { localDate } from "./closing";
import { USE_MOCK_PURCHASES as USE_MOCK } from "./config";
import { mockAddItem, type Category } from "./inventory";

export const CATEGORIES = [
  { value: "NEW_GOLD", label: "طلای نو" },
  { value: "USED_GOLD", label: "طلای دست دوم" },
  { value: "BROKEN_GOLD", label: "طلای شکسته" },
  { value: "BULLION", label: "شمش" },
  { value: "MELTED_GOLD", label: "آب‌شده" },
  { value: "COIN", label: "سکه" },
  { value: "OTHER", label: "سایر" },
];

export interface PurchaseInput {
  partyId: number;
  partyName: string;
  category: string;
  categoryLabel: string;
  carat: number;
  weight: string;
  purchasePricePerGram?: string;
  paid: string;
  total: string;
  idempotencyKey: string;
}

export interface PurchaseResult {
  id: number;
  invoice_number: string;
  grand_total_toman: string;
  paymentWarning?: boolean;
}

interface InvoiceApi {
  id: number;
  invoice_number: string;
  total_amount: string;
}

interface PurchasePreviewApi {
  totals: {
    total_amount: string;
  };
}

function purchaseItem(input: {
  category: string;
  categoryLabel: string;
  carat: number;
  weight: string;
  purchasePricePerGram?: string;
}) {
  return {
    item_name: input.categoryLabel,
    category: input.category,
    quantity: 1,
    weight_grams: input.weight,
    // Purity is expressed in per-mille units (18 carat = 750).
    purity: Math.round((input.carat * 1000) / 24),
    ownership_type: "SHOP_OWNED",
    ...(input.purchasePricePerGram
      ? { purchase_price_per_gram: input.purchasePricePerGram }
      : {}),
  };
}

export async function previewPurchase(input: {
  category: string;
  categoryLabel: string;
  carat: number;
  weight: string;
  purchasePricePerGram?: string;
}): Promise<PurchasePreviewApi> {
  return api<PurchasePreviewApi>("/invoices/preview/", {
    method: "POST",
    body: JSON.stringify({
      invoice_type: "PURCHASE",
      invoice_date: localDate(),
      items: [purchaseItem(input)],
    }),
  });
}

export async function createPurchase(input: PurchaseInput): Promise<PurchaseResult> {
  if (USE_MOCK) {
    await new Promise((resolve) => setTimeout(resolve, 600));
    mockAddItem(
      input.categoryLabel,
      input.category as Category,
      input.weight,
      Math.round((input.carat * 1000) / 24),
      1
    );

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
      gold_price: input.purchasePricePerGram ?? "",
    });
    localStorage.setItem("mock_sales", JSON.stringify(list));
    return result;
  }

  const draft = await api<InvoiceApi>("/invoices/", {
    method: "POST",
    body: JSON.stringify({
      invoice_type: "PURCHASE",
      invoice_date: localDate(),
      party_id: input.partyId,
      items: [purchaseItem(input)],
    }),
  });

  const done = await api<InvoiceApi>("/invoices/" + draft.id + "/finalize/", {
    method: "POST",
  });

  let paymentWarning = false;
  if (Number(input.paid) > 0) {
    try {
      await api("/payments/", {
        method: "POST",
        headers: { "Idempotency-Key": input.idempotencyKey + "-payment" },
        body: JSON.stringify({
          party_id: input.partyId,
          invoice_id: draft.id,
          direction: "PAID",
          method: "MONEY",
          amount_money: input.paid,
          payment_method: "CASH",
          idempotency_key: input.idempotencyKey + "-payment",
        }),
      });
    } catch {
      // The purchase invoice is finalized; do not retry by creating another purchase.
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
