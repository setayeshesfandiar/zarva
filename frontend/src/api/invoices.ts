import { USE_MOCK } from "./config";

export type InvoiceKind = "SALE" | "PURCHASE" | "CORRECTION" | "RETURN";

export interface Invoice {
  id: number;
  invoice_number: string;
  kind: InvoiceKind;
  party_name: string;
  created_at: string;
  grand_total_toman: string;
  received_toman: string;
  related_to?: string; // شماره‌ی فاکتور اصلی (برای اصلاحیه و مرجوعی)
  description?: string;
  weight?: string;
  carat?: number;
  gold_price?: string;
}

// داده‌ی نمونه مطابق Figma
const SEED: Invoice[] = [
  {
    id: 5,
    invoice_number: "SAL-001024",
    kind: "SALE",
    party_name: "نام مشتری",
    created_at: "2026-11-14T09:40:00Z",
    grand_total_toman: "18500000",
    received_toman: "18500000",
    description: "طلای نو ZR-0001",
    weight: "3.500",
    carat: 18,
    gold_price: "7500000",
  },
  {
    id: 4,
    invoice_number: "PUR-001023",
    kind: "PURCHASE",
    party_name: "نام فروشنده",
    created_at: "2026-11-14T08:10:00Z",
    grand_total_toman: "9200000",
    received_toman: "5000000",
  },
  {
    id: 3,
    invoice_number: "SAL-001022",
    kind: "SALE",
    party_name: "نام مشتری",
    created_at: "2026-11-13T10:30:00Z",
    grand_total_toman: "31000000",
    received_toman: "31000000",
  },
  {
    id: 2,
    invoice_number: "RET-001021",
    kind: "RETURN",
    party_name: "نام مشتری",
    created_at: "2026-11-13T09:00:00Z",
    grand_total_toman: "4500000",
    received_toman: "0",
    related_to: "SAL-001011",
  },
  {
    id: 1,
    invoice_number: "COR-001020",
    kind: "CORRECTION",
    party_name: "نام مشتری",
    created_at: "2026-11-12T09:50:00Z",
    grand_total_toman: "800000",
    received_toman: "0",
    related_to: "SAL-001015",
  },
];

export async function listInvoices(): Promise<Invoice[]> {
  if (!USE_MOCK) {
    // قالب پاسخ فهرست فاکتورها هنوز در API_CONTRACT نهایی نیست (TD-04).
    // بعد از نهایی شدن، اینجا GET /sales/ و /purchases/ را وصل می‌کنیم.
    throw new Error("INVOICE_LIST_NOT_READY");
  }
  const saved: Invoice[] = JSON.parse(localStorage.getItem("mock_sales") ?? "[]");
  return [...SEED, ...saved].sort((a, b) =>
    b.created_at.localeCompare(a.created_at)
  );
}