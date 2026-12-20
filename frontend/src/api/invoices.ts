import { api } from "./client";
import { USE_MOCK_INVOICES } from "./config";

export type InvoiceKind = "SALE" | "PURCHASE" | "CORRECTION" | "RETURN";

export interface Invoice {
  id: number;
  invoice_number: string;
  kind: InvoiceKind;
  party_name: string;
  party_id?: number;
  created_at: string;
  invoice_date?: string;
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

interface InvoiceItemApi {
  product_name: string;
  weight_grams: string;
  purity: number;
}

interface InvoiceApi {
  id: number;
  invoice_number: string;
  invoice_type: "SALE" | "PURCHASE";
  status: "DRAFT" | "FINALIZED" | "REVERSED";
  party: number | null;
  party_name: string | null;
  items: InvoiceItemApi[];
  rate_snapshot?: { rate_per_gram?: string };
  total_amount: string;
  paid_amount?: string;
  created_at: string;
  invoice_date: string;
}

function fromApi(inv: InvoiceApi): Invoice {
  const first = inv.items[0];
  const weight = inv.items.reduce((sum, i) => sum + Number(i.weight_grams), 0);
  return {
    id: inv.id,
    invoice_number: inv.invoice_number,
    kind: inv.invoice_type,
    party_name: inv.party_name ?? "—",
    party_id: inv.party ?? undefined,
    created_at: inv.created_at,
    invoice_date: inv.invoice_date,
    grand_total_toman: inv.total_amount,
    received_toman: inv.paid_amount ?? "0",
    description: first?.product_name,
    weight: weight.toFixed(3),
    carat: first ? Math.round((first.purity * 24) / 1000) : undefined,
    gold_price: inv.rate_snapshot?.rate_per_gram,
  };
}

export async function listInvoices(): Promise<Invoice[]> {
  if (!USE_MOCK_INVOICES) {
    const list: InvoiceApi[] = [];
    for (let page = 1; page <= 1000; page += 1) {
      const batch = await api<InvoiceApi[]>(`/invoices/?page_size=100&page=${page}`);
      list.push(...batch);
      if (batch.length < 100) break;
    }
    return list
      .filter((inv) => inv.status === "FINALIZED")
      .map(fromApi)
      .sort((a, b) => b.created_at.localeCompare(a.created_at));
  }
  const saved: Invoice[] = JSON.parse(localStorage.getItem("mock_sales") ?? "[]");
  return [...SEED, ...saved].sort((a, b) =>
    b.created_at.localeCompare(a.created_at)
  );
}