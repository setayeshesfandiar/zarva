import Decimal from "decimal.js";
import { api } from "./client";
import { USE_MOCK } from "./config";

export interface ClosingSnapshot {
  purchase_count: number;
  purchase_total: string;
  sale_count: number;
  sale_total: string;
  received_total: string;
  paid_total: string;
  rial_turnover: string;
  gold_turnover: string;
  discrepancy: boolean | null;
}

export type ClosingStatus = "CLOSED" | "REOPENED";

export interface DailyClosing {
  id: number;
  closing_date: string;
  closed_at: string;
  snapshot: ClosingSnapshot;
  status: ClosingStatus;
  reopened_at?: string;
  reopen_reason?: string;
}

const KEY = "mock_closings";

export function localDate(): string {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return d.getFullYear() + "-" + m + "-" + day;
}

function readClosings(): DailyClosing[] {
  const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]") as DailyClosing[];
  return raw;
}

function writeClosings(list: DailyClosing[]) {
  localStorage.setItem(KEY, JSON.stringify(list));
}

interface ClosingApi {
  id: number;
  date: string;
  summary: {
    invoices?: {
      sales_count?: number;
      purchase_count?: number;
      sales_total?: string;
      purchase_total?: string;
    };
    payments?: {
      money_received?: string;
      money_paid?: string;
    };
    inventory_movements?: {
      weight_delta_grams?: string;
    };
  };
  closed_at: string;
  reopened_at: string | null;
}

interface ClosingStatusApi {
  date: string;
  is_closed: boolean;
  closing: ClosingApi | null;
}

function fromApi(closing: ClosingApi): DailyClosing {
  const invoices = closing.summary.invoices ?? {};
  const payments = closing.summary.payments ?? {};
  const inventory = closing.summary.inventory_movements ?? {};
  const received = payments.money_received ?? "0";
  const paid = payments.money_paid ?? "0";
  return {
    id: closing.id,
    closing_date: closing.date,
    closed_at: closing.closed_at,
    reopened_at: closing.reopened_at ?? undefined,
    status: closing.reopened_at ? "REOPENED" : "CLOSED",
    snapshot: {
      purchase_count: invoices.purchase_count ?? 0,
      purchase_total: invoices.purchase_total ?? "0",
      sale_count: invoices.sales_count ?? 0,
      sale_total: invoices.sales_total ?? "0",
      received_total: received,
      paid_total: paid,
      rial_turnover: new Decimal(received).minus(paid).toString(),
      gold_turnover: inventory.weight_delta_grams ?? "0",
      // The backend does not currently calculate an inventory discrepancy.
      // Keep this unknown instead of incorrectly reporting "no discrepancy".
      discrepancy: null,
    },
  };
}

export async function listTodayClosings(): Promise<DailyClosing[]> {
  if (USE_MOCK) {
    return readClosings()
      .filter((c) => c.closing_date === localDate())
      .sort((a, b) => b.id - a.id);
  }
  const status = await api<ClosingStatusApi>("/day-closing/");
  return status.closing ? [fromApi({ ...status.closing, date: status.date })] : [];
}

export async function closeDay(
  snapshot: ClosingSnapshot,
  idempotencyKey: string
): Promise<DailyClosing> {
  if (USE_MOCK) {
    const list = readClosings();
    const id = Math.max(0, ...list.map((c) => c.id)) + 1;
    const closing: DailyClosing = {
      id,
      closing_date: localDate(),
      closed_at: new Date().toISOString(),
      snapshot,
      status: "CLOSED",
    };
    writeClosings([...list, closing]);
    return closing;
  }
  const result = await api<{ id: number; date: string; summary: ClosingApi["summary"]; closed_at: string }>(
    "/day-closing/",
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ notes: "" }),
    }
  );
  return fromApi({ ...result, reopened_at: null });
}

export async function reopenDay(reason: string): Promise<void> {
  if (USE_MOCK) {
    const list = readClosings();
    const latest = [...list]
      .filter((c) => c.closing_date === localDate())
      .sort((a, b) => b.id - a.id)[0];
    if (!latest || latest.status !== "CLOSED") return;
    writeClosings(list.map((c) => c.id === latest.id
      ? { ...c, status: "REOPENED", reopened_at: new Date().toISOString(), reopen_reason: reason }
      : c));
    return;
  }
  await api("/day-closing/reopen/", {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function listClosedDates(): Promise<string[]> {
  if (USE_MOCK) {
    return readClosings()
      .filter((c) => c.status === "CLOSED")
      .map((c) => c.closing_date);
  }
  const status = await api<ClosingStatusApi>("/day-closing/");
  return status.is_closed ? [status.date] : [];
}
