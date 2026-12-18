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
  discrepancy: boolean;
}

export type ClosingStatus = "CLOSED" | "REOPENED";

export interface DailyClosing {
  id: number;
  closing_date: string; // YYYY-MM-DD به وقت محلی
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

// رکوردهای قدیمی که فیلد status ندارند، «بسته‌شده» حساب می‌شوند
function readClosings(): DailyClosing[] {
  const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]") as (Omit<
    DailyClosing,
    "status"
  > & { status?: ClosingStatus })[];
  return raw.map((c) => ({ ...c, status: c.status ?? "CLOSED" }));
}

function writeClosings(list: DailyClosing[]) {
  localStorage.setItem(KEY, JSON.stringify(list));
}

// همه‌ی نسخه‌های بستن‌شده‌ی امروز، جدیدترین اول
export async function listTodayClosings(): Promise<DailyClosing[]> {
  if (!USE_MOCK) {
    // رفتار GET /daily-closing/ و بازگشایی روز هنوز نهایی نیست (BD-16)
    throw new Error("CLOSING_NOT_READY");
  }
  const today = localDate();
  return readClosings()
    .filter((c) => c.closing_date === today)
    .sort((a, b) => b.id - a.id);
}

export async function closeDay(
  snapshot: ClosingSnapshot,
  idempotencyKey: string
): Promise<DailyClosing> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 500));
    const list = readClosings();
    const today = localDate();
    const todays = list
      .filter((c) => c.closing_date === today)
      .sort((a, b) => b.id - a.id);

    // اگر الان بسته است، درخواست تکراری گزارش قبلی را برمی‌گرداند
    if (todays.length > 0 && todays[0].status === "CLOSED") return todays[0];

    const maxId = list.length > 0 ? Math.max(...list.map((c) => c.id)) : 0;
    const closing: DailyClosing = {
      id: maxId + 1,
      closing_date: today,
      closed_at: new Date().toISOString(),
      snapshot: snapshot,
      status: "CLOSED",
    };
    writeClosings([...list, closing]);
    return closing;
  }

  const res = await api<{ id: number; closing_date: string; created_at: string }>(
    "/daily-closing/",
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ closing_date: localDate(), notes: "" }),
    }
  );
  return {
    id: res.id,
    closing_date: res.closing_date,
    closed_at: res.created_at,
    snapshot: snapshot,
    status: "CLOSED",
  };
}

// گزارش بسته‌شده پاک نمی‌شود. فقط «بازشده» می‌شود و دلیلش ثبت می‌ماند
export async function reopenDay(reason: string): Promise<void> {
  if (!USE_MOCK) {
    // در API_CONTRACT هنوز Endpoint بازگشایی روز نیست (BD-16)
    throw new Error("REOPEN_NOT_READY");
  }
  await new Promise((r) => setTimeout(r, 400));
  const list = readClosings();
  const today = localDate();
  const todays = list
    .filter((c) => c.closing_date === today)
    .sort((a, b) => b.id - a.id);

  // اگر روز بسته نیست (مثلاً درخواست تکراری)، تغییری نمی‌دهیم
  if (todays.length === 0) return;
  if (todays[0].status !== "CLOSED") return;

  const targetId = todays[0].id;
  writeClosings(
    list.map((c) =>
      c.id === targetId
        ? {
            ...c,
            status: "REOPENED" as ClosingStatus,
            reopened_at: new Date().toISOString(),
            reopen_reason: reason,
          }
        : c
    )
  );
}
// تاریخ‌هایی که الان «بسته» هستند (آخرین نسخه‌شان بسته‌شده است)
export async function listClosedDates(): Promise<string[]> {
  if (!USE_MOCK) throw new Error("CLOSING_NOT_READY");
  const latest = new Map<string, DailyClosing>();
  for (const c of readClosings()) {
    const cur = latest.get(c.closing_date);
    if (!cur || c.id > cur.id) latest.set(c.closing_date, c);
  }
  return Array.from(latest.values())
    .filter((c) => c.status === "CLOSED")
    .map((c) => c.closing_date);
}