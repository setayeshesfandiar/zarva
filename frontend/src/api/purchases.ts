import { api } from "./client";
import { USE_MOCK_PURCHASES as USE_MOCK } from "./config";
import { mockAddItem } from "./inventory";

// مقادیر فعلی بک‌اند. MELTED_GOLD و COIN بعد از اضافه شدن در بک‌اند برمی‌گردند
export const CATEGORIES = [
  { value: "NEW_GOLD", label: "طلای نو" },
  { value: "USED_GOLD", label: "طلای دست دوم" },
  { value: "BROKEN_GOLD", label: "طلای شکسته" },
  { value: "BULLION", label: "شمش" },
  { value: "OTHER", label: "سایر" },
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

interface InvoiceApi {
  id: number;
  invoice_number: string;
  total_amount: string;
}

// پیشرفت هر ثبت. تلاش دوباره با همان کلید، مراحل انجام‌شده را تکرار نمی‌کند
interface Progress {
  productId?: number;
  invoiceId?: number;
  result?: PurchaseResult;
}
const progress = new Map<string, Progress>();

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
    // عیار محصول و ردیف فاکتور در API هزارمی است (۱۸ عیار = ۷۵۰)
    const purity = Math.round((input.carat * 1000) / 24);
    const p = progress.get(input.idempotencyKey) ?? {};
      progress.set(input.idempotencyKey, p);

      if (p.productId === undefined) {
        const product = await api<{ id: number }>("/products/", {
          method: "POST",
          body: JSON.stringify({
            name: input.categoryLabel,
            category: input.category,
            purity: purity,
            weight_grams: input.weight,
            quantity: 1,
            ownership_type: "SHOP_OWNED",
          }),
        });
        p.productId = product.id;
      }

      if (p.invoiceId === undefined) {
        const draft = await api<InvoiceApi>("/invoices/", {
          method: "POST",
          body: JSON.stringify({
            invoice_type: "PURCHASE",
            party_id: input.partyId,
            items: [
              {
                product_id: p.productId,
                quantity: 1,
                weight_grams: input.weight,
                purity: purity,
              },
            ],
          }),
        });
        p.invoiceId = draft.id;
      }

      if (p.result === undefined) {
        const done = await api<InvoiceApi>("/invoices/" + p.invoiceId + "/finalize/", {
          method: "POST",
        });
        p.result = {
          id: done.id,
          invoice_number: done.invoice_number,
          grand_total_toman: done.total_amount.split(".")[0],
        };
      }

      if (Number(input.paid) > 0) {
        await api("/payments/", {
          method: "POST",
          body: JSON.stringify({
            party_id: input.partyId,
            invoice_id: p.invoiceId,
            direction: "PAID",
            method: "MONEY",
            amount_money: input.paid,
            idempotency_key: input.idempotencyKey + "-payment",
          }),
        });
      }

      return p.result;
}