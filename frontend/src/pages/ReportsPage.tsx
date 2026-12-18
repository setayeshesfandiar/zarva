import { useEffect, useState } from "react";
import Decimal from "decimal.js";
import { api } from "../api/client";
import { listInvoices, type Invoice } from "../api/invoices";
import { listClosedDates } from "../api/closing";
import { messageFor } from "../api/errors";
import { Badge, Card, PageHeader, btnSecondary } from "../components/ui";
import { formatDate, formatToman } from "../utils/format";

type RangeKey = "WEEK" | "MONTH" | "QUARTER";

const RANGES: { key: RangeKey; label: string }[] = [
  { key: "WEEK", label: "هفته جاری" },
  { key: "MONTH", label: "ماه جاری" },
  { key: "QUARTER", label: "سه ماه اخیر" },
];

const WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];

function addDays(d: Date, n: number): Date {
  const r = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  r.setDate(r.getDate() + n);
  return r;
}

// کلید روز به وقت محلی: YYYY-MM-DD
function dayKey(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return d.getFullYear() + "-" + m + "-" + day;
}

// شماره‌ی روز در ماه شمسی (برای پیدا کردن اول ماه)
function jalaliDay(d: Date): number {
  return Number(new Intl.DateTimeFormat("fa-IR-u-nu-latn", { day: "numeric" }).format(d));
}

function rangeStart(range: RangeKey): Date {
  const now = new Date();
  // هفته از شنبه شروع می‌شود (در JavaScript شنبه = ۶)
  if (range === "WEEK") return addDays(now, -((now.getDay() + 1) % 7));
  if (range === "MONTH") return addDays(now, -(jalaliDay(now) - 1));
  return addDays(now, -90); // سه ماه تقریبی
}

function gramText(v: Decimal): string {
  return (
    Number(v.toString()).toLocaleString("fa-IR", { maximumFractionDigits: 3 }) + " گرم"
  );
}

function Stat(props: { label: string; value: string; note: string; dark?: boolean }) {
  const box = props.dark ? "bg-forest text-ivory" : "bg-white text-espresso";
  const soft = props.dark ? "text-sand" : "text-muted";
  return (
    <div className={"rounded-2xl p-5 shadow-card " + box}>
      <div className={"text-[13px] " + soft}>{props.label}</div>
      <div className="mt-2 text-[22px] font-bold">{props.value}</div>
      <div className={"mt-1 text-[13px] " + soft}>{props.note}</div>
    </div>
  );
}

interface DayRow {
  key: string;
  buys: number;
  sales: number;
  rial: Decimal;
  gold: Decimal;
}

interface ReportApi {
  sales: { count: number; total: string };
  purchases: { count: number; total: string };
  payments: { money_received: string; money_paid: string };
  inventory_movements: { weight_delta_grams: string };
}

export default function ReportsPage() {
  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [closedDates, setClosedDates] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const [range, setRange] = useState<RangeKey>("WEEK");
  const [summary, setSummary] = useState<ReportApi | null>(null);

  useEffect(() => {
    listInvoices()
      .then(setInvoices)
      .catch((e) => setError(messageFor(e)));
    listClosedDates()
      .then(setClosedDates)
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    const dateFrom = dayKey(rangeStart(range));
    const dateTo = dayKey(new Date());
    setSummary(null);
    api<ReportApi>(`/reports/?date_from=${dateFrom}&date_to=${dateTo}`)
      .then(setSummary)
      .catch((e) => setError(messageFor(e)));
  }, [range]);

  // فقط خرید و فروش وارد گزارش می‌شوند
  const trades = (invoices ? invoices : []).filter(
    (i) => i.kind === "SALE" || i.kind === "PURCHASE"
  );

  // ---- بازه‌ی انتخاب‌شده ----
  const start = rangeStart(range).getTime();
  const inRange = trades.filter((i) => new Date(i.created_at).getTime() >= start);

  let salesCount = 0;
  let buysCount = 0;
  let salesSum = new Decimal(0);
  let buysSum = new Decimal(0);
  let goldIn = new Decimal(0);
  let goldOut = new Decimal(0);
  const rowMap = new Map<string, DayRow>();

  for (const inv of inRange) {
    const key = dayKey(new Date(inv.created_at));
    let row = rowMap.get(key);
    if (!row) {
      row = { key: key, buys: 0, sales: 0, rial: new Decimal(0), gold: new Decimal(0) };
      rowMap.set(key, row);
    }
    const total = new Decimal(inv.grand_total_toman);
    const weight = new Decimal(inv.weight ?? "0");
    if (inv.kind === "SALE") {
      salesCount += 1;
      salesSum = salesSum.plus(total);
      goldOut = goldOut.plus(weight);
      row.sales += 1;
      row.rial = row.rial.plus(total);
      row.gold = row.gold.minus(weight);
    } else {
      buysCount += 1;
      buysSum = buysSum.plus(total);
      goldIn = goldIn.plus(weight);
      row.buys += 1;
      row.rial = row.rial.minus(total);
      row.gold = row.gold.plus(weight);
    }
  }

  const rows = Array.from(rowMap.values()).sort((a, b) => b.key.localeCompare(a.key));

  // ---- نمودار: فروش روزانه‌ی هفته‌ی جاری (مستقل از بازه‌ی انتخاب‌شده) ----
  const weekStart = rangeStart("WEEK");
  const week = WEEKDAYS.map((label, i) => {
    const key = dayKey(addDays(weekStart, i));
    let total = new Decimal(0);
    for (const inv of trades) {
      if (inv.kind === "SALE" && dayKey(new Date(inv.created_at)) === key) {
        total = total.plus(inv.grand_total_toman);
      }
    }
    return { label: label, total: total };
  });
  let weekMax = new Decimal(0);
  for (const d of week) if (d.total.gt(weekMax)) weekMax = d.total;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="گزارش‌ها"
        subtitle="خلاصه عملکرد مغازه"
        actions={
          <button
            type="button"
            disabled
            title="خروجی گزارش هنوز در محدوده‌ی MVP تأیید نشده است"
            className={btnSecondary + " disabled:opacity-40"}
          >
            خروجی گزارش
          </button>
        }
      />

      {error && (
        <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">{error}</div>
      )}

      <div className="flex flex-wrap gap-2">
        {RANGES.map((r) => (
          <button
            key={r.key}
            type="button"
            aria-pressed={range === r.key}
            onClick={() => setRange(r.key)}
            className={
              "px-4 py-2 rounded-full text-[13px] border " +
              (range === r.key
                ? "bg-forest text-ivory border-forest"
                : "bg-white text-espresso border-sand")
            }
          >
            {r.label}
          </button>
        ))}
        <button
          type="button"
          disabled
          title="انتخاب بازه‌ی دلخواه نیاز به انتخابگر تاریخ شمسی دارد"
          className="px-4 py-2 rounded-full text-[13px] border bg-white text-espresso border-sand opacity-40"
        >
          بازه دلخواه
        </button>
      </div>

      <section className="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
        <Stat
          label="جمع فروش"
          value={summary ? formatToman(summary.sales.total) : "—"}
          note={summary ? summary.sales.count.toLocaleString("fa-IR") + " معامله" : "—"}
        />
        <Stat
          label="جمع خرید"
          value={summary ? formatToman(summary.purchases.total) : "—"}
          note={summary ? summary.purchases.count.toLocaleString("fa-IR") + " معامله" : "—"}
        />
        <Stat
          dark
          label="گردش ریالی"
          value={summary ? formatToman(new Decimal(summary.payments.money_received).minus(summary.payments.money_paid).toString()) : "—"}
          note="دریافت منهای پرداخت"
        />
        <Stat
          dark
          label="گردش طلایی"
          value={summary ? gramText(new Decimal(summary.inventory_movements.weight_delta_grams)) : "—"}
          note="ورودی منهای خروجی موجودی"
        />
      </section>

      <Card compact>
        <h2 className="text-lg font-bold">فروش روزانه این هفته</h2>
        {weekMax.gt(0) ? (
          <div className="flex items-end gap-3 h-[210px] mt-4 border-b border-sand">
            {week.map((d) => {
              const h = Math.max(4, Math.round(d.total.div(weekMax).toNumber() * 170));
              return (
                <div
                  key={d.label}
                  className="flex-1 flex flex-col items-center gap-1.5 justify-end"
                >
                  <div
                    title={formatToman(d.total.toString()) + " تومان"}
                    style={{ height: h + "px" }}
                    className="w-full max-w-[44px] bg-forest rounded-t-lg"
                  />
                  <span className="text-xs text-muted">{d.label}</span>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-sm text-muted py-10 text-center">
            در این هفته هنوز فروشی ثبت نشده است.
          </p>
        )}
      </Card>

      <Card compact className="flex flex-col gap-3 overflow-x-auto">
        <h2 className="text-lg font-bold">خلاصه روزها</h2>

        {invoices && rows.length === 0 && (
          <p className="text-sm text-muted py-6 text-center">
            در این بازه معامله‌ای ثبت نشده است.
          </p>
        )}

        {rows.length > 0 && (
          <table className="w-full min-w-[560px] border-collapse text-sm">
            <thead>
              <tr className="bg-ivory text-muted text-[13px] text-right">
                <th className="px-3 py-2.5 font-medium">تاریخ</th>
                <th className="px-3 py-2.5 font-medium">خرید</th>
                <th className="px-3 py-2.5 font-medium">فروش</th>
                <th className="px-3 py-2.5 font-medium">گردش ریالی</th>
                <th className="px-3 py-2.5 font-medium">گردش طلایی</th>
                <th className="px-3 py-2.5 font-medium">وضعیت روز</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.key} className="border-b border-sand last:border-0">
                  <td className="px-3 py-3.5">
                    {formatDate(new Date(r.key + "T12:00:00").toISOString())}
                  </td>
                  <td className="px-3 py-3.5">{r.buys.toLocaleString("fa-IR")}</td>
                  <td className="px-3 py-3.5">{r.sales.toLocaleString("fa-IR")}</td>
                  <td className="px-3 py-3.5">{formatToman(r.rial.toString())}</td>
                  <td className="px-3 py-3.5">{gramText(r.gold)}</td>
                  <td className="px-3 py-3.5">
                    {closedDates === null ? (
                      "—"
                    ) : closedDates.includes(r.key) ? (
                      <Badge tone="success">بسته‌شده</Badge>
                    ) : (
                      <Badge tone="warning">باز</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}