import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Decimal from "decimal.js";
import { listGoldPrices, type GoldPrice } from "../api/goldPrice";
import { listInvoices, type Invoice, type InvoiceKind } from "../api/invoices";
import {
  CATEGORY_LABEL,
  listInventory,
  type Category,
  type InventoryItem,
} from "../api/inventory";
import { Badge, Card, PageHeader, btnPrimary, btnSecondary } from "../components/ui";
import { formatToman, formatTime } from "../utils/format";
import { formatLongDate } from "../utils/format";

const KIND_LABEL: Record<InvoiceKind, string> = {
  SALE: "فروش",
  PURCHASE: "خرید",
  CORRECTION: "اصلاحیه",
  RETURN: "مرجوعی",
};

const CATEGORY_ORDER: Category[] = [
  "NEW_GOLD",
  "USED_GOLD",
  "BROKEN_GOLD",
  "MELTED_GOLD",
  "COIN",
];

function isToday(iso: string): boolean {
  return new Date(iso).toDateString() === new Date().toDateString();
}

function sum(list: string[]): Decimal {
  let total = new Decimal(0);
  for (const v of list) total = total.plus(v);
  return total;
}

function StatusBadge({ inv }: { inv: Invoice }) {
  if (inv.related_to) return <Badge>اصلاحی</Badge>;
  const got = new Decimal(inv.received_toman);
  if (got.gte(inv.grand_total_toman)) return <Badge tone="success">تسویه‌شده</Badge>;
  if (got.gt(0)) return <Badge tone="warning">تسویه ناقص</Badge>;
  return <Badge>تسویه نشده</Badge>;
}

function Stat(props: {
  label: string;
  value: string;
  unit?: string;
  note: string;
  dark?: boolean;
}) {
  const box = props.dark ? "bg-forest text-ivory" : "bg-white text-espresso";
  const soft = props.dark ? "text-sand" : "text-muted";
  return (
    <div className={"rounded-2xl p-5 shadow-card " + box}>
      <div className={"text-[13px] " + soft}>{props.label}</div>
      <div className="mt-2 text-[22px] font-bold">
        {props.value}
        {props.unit && (
          <span className="mr-1 text-sm font-normal">{props.unit}</span>
        )}
      </div>
      <div className={"mt-1 text-[13px] " + soft}>{props.note}</div>
    </div>
  );
}

export default function DashboardPage() {
  // null یعنی هنوز نیامده یا دریافتش ناموفق بوده. فقط همان بخش «—» نشان می‌دهد
  const [prices, setPrices] = useState<GoldPrice[] | null>(null);
  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [items, setItems] = useState<InventoryItem[] | null>(null);

  useEffect(() => {
    listGoldPrices()
      .then(setPrices)
      .catch(() => undefined);
    listInvoices()
      .then(setInvoices)
      .catch(() => undefined);
    listInventory()
      .then(setItems)
      .catch(() => undefined);
  }, []);

  const today = formatLongDate();

  const active = prices && prices.length > 0 ? prices[0] : null;

  const todays = invoices ? invoices.filter((i) => isToday(i.created_at)) : [];
  const sales = todays.filter((i) => i.kind === "SALE");
  const buys = todays.filter((i) => i.kind === "PURCHASE");
  const salesSum = sum(sales.map((i) => i.grand_total_toman));
  const buysSum = sum(buys.map((i) => i.grand_total_toman));
  // تعریف گردش‌ها مطابق اعداد فیگما: فروش منهای خرید، و وزن خرید منهای وزن فروش
  const rialTurnover = salesSum.minus(buysSum);
  const goldIn = sum(buys.map((i) => i.weight ?? "0"));
  const goldOut = sum(sales.map((i) => i.weight ?? "0"));
  const goldTurnover = goldIn.minus(goldOut);

  const latest = invoices ? invoices.slice(0, 4) : [];

  function countOf(c: Category): number {
    if (!items) return 0;
    return items.filter((i) => i.category === c && i.status === "AVAILABLE").length;
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="داشبورد"
        subtitle={today}
        actions={
          <>
            <Link to="/purchases/new" className={btnSecondary}>
              خرید جدید
            </Link>
            <Link to="/sales/new" className={btnPrimary}>
              فروش جدید
            </Link>
          </>
        }
      />
      <Card compact accent className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-[13px] text-muted">قیمت امروز هر گرم طلای ۱۸ عیار</div>
          <div className="mt-1.5 text-[28px] font-bold">
            {active ? formatToman(active.price_per_gram_toman) : "—"}{" "}
            <span className="text-sm font-normal text-muted">تومان</span>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-[13px] text-muted">
            آخرین ثبت: {active ? formatTime(active.effective_at) : "—"}
          </span>
          <Link
            to="/gold-price"
            className="h-10 px-5 rounded-xl border border-forest text-forest text-sm flex items-center"
          >
            ثبت قیمت جدید
          </Link>
        </div>
      </Card>

      <section className="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
        <Stat
          label="فروش امروز"
          value={invoices ? formatToman(salesSum.toString()) : "—"}
          note={invoices ? sales.length.toLocaleString("fa-IR") + " معامله" : "—"}
        />
        <Stat
          label="خرید امروز"
          value={invoices ? formatToman(buysSum.toString()) : "—"}
          note={invoices ? buys.length.toLocaleString("fa-IR") + " معامله" : "—"}
        />
        <Stat
          dark
          label="گردش ریالی امروز"
          value={invoices ? formatToman(rialTurnover.toString()) : "—"}
          note="دریافت منهای پرداخت"
        />
        <Stat
          dark
          label="گردش طلایی امروز"
          value={
            invoices
              ? Number(goldTurnover.toString()).toLocaleString("fa-IR", {
                  maximumFractionDigits: 3,
                })
              : "—"
          }
          unit={invoices ? "گرم" : undefined}
          note="ورودی منهای خروجی"
        />
      </section>

      <section className="flex flex-wrap items-start gap-4">
        <Card compact className="flex-[2] min-w-[380px] overflow-x-auto">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-bold">آخرین معاملات</h2>
            <Link to="/invoices" className="text-[13px] text-forest font-medium">
              مشاهده همه
            </Link>
          </div>

          {invoices && latest.length === 0 && (
            <p className="text-sm text-muted py-6 text-center">
              هنوز معامله‌ای ثبت نشده است.
            </p>
          )}
          {!invoices && <p className="text-sm text-muted">در دسترس نیست.</p>}

          {latest.length > 0 && (
            <table className="w-full min-w-[420px] border-collapse text-sm">
              <thead>
                <tr className="bg-ivory text-muted text-[13px] text-right">
                  <th className="px-3 py-2.5 font-medium">شماره</th>
                  <th className="px-3 py-2.5 font-medium">نوع</th>
                  <th className="px-3 py-2.5 font-medium">شخص</th>
                  <th className="px-3 py-2.5 font-medium">مبلغ (تومان)</th>
                  <th className="px-3 py-2.5 font-medium">وضعیت</th>
                </tr>
              </thead>
              <tbody>
                {latest.map((inv) => (
                  <tr key={inv.id} className="border-b border-sand last:border-0">
                    <td className="px-3 py-3.5 text-right" dir="ltr">
                      {inv.invoice_number}
                    </td>
                    <td className="px-3 py-3.5">{KIND_LABEL[inv.kind]}</td>
                    <td className="px-3 py-3.5">{inv.party_name}</td>
                    <td className="px-3 py-3.5">{formatToman(inv.grand_total_toman)}</td>
                    <td className="px-3 py-3.5">
                      <StatusBadge inv={inv} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <div className="flex-1 min-w-[260px] flex flex-col gap-4">
          <Card compact>
            <h2 className="text-base font-bold mb-3">موجودی بر اساس نوع</h2>
            {CATEGORY_ORDER.map((c, idx) => (
              <div
                key={c}
                className={
                  "flex justify-between py-2.5 text-sm " +
                  (idx < CATEGORY_ORDER.length - 1 ? "border-b border-sand" : "")
                }
              >
                <span>{CATEGORY_LABEL[c]}</span>
                <b>
                  {items
                    ? countOf(c).toLocaleString("fa-IR") +
                      (c === "COIN" ? " عدد" : " قطعه")
                    : "—"}
                </b>
              </div>
            ))}
          </Card>

          <div className="bg-sand rounded-2xl px-6 py-5">
            <div className="text-base font-bold">بستن روز</div>
            <div className="mt-1.5 mb-3.5 text-[13px] text-muted">
              پس از بررسی معاملات، روز را ببندید.
            </div>
            <Link
              to="/daily-closing"
              className="h-11 w-full rounded-xl bg-forest text-ivory text-sm font-medium flex items-center justify-center"
            >
              شروع بستن روز
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}