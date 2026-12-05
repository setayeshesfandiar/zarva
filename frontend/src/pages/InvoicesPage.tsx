import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Decimal from "decimal.js";
import { listInvoices, type Invoice, type InvoiceKind } from "../api/invoices";
import { messageFor } from "../api/errors";
import { Badge, Card, PageHeader, btnPrimary, btnSecondary } from "../components/ui";
import { formatDate, formatToman, formatWeight } from "../utils/format";

type Filter = "ALL" | InvoiceKind;

const KIND_LABEL: Record<InvoiceKind, string> = {
  SALE: "فروش",
  PURCHASE: "خرید",
  CORRECTION: "اصلاحیه",
  RETURN: "مرجوعی",
};

const FILTERS: { key: Filter; label: string }[] = [
  { key: "ALL", label: "همه" },
  { key: "SALE", label: "فروش" },
  { key: "PURCHASE", label: "خرید" },
  { key: "CORRECTION", label: "اصلاحیه" },
  { key: "RETURN", label: "مرجوعی" },
];

function StatusBadge({ inv }: { inv: Invoice }) {
  if (inv.related_to) return <Badge>{"مرتبط با " + inv.related_to}</Badge>;
  const got = new Decimal(inv.received_toman);
  if (got.gte(inv.grand_total_toman)) return <Badge tone="success">تسویه‌شده</Badge>;
  if (got.gt(0)) return <Badge tone="warning">تسویه ناقص</Badge>;
  return <Badge>تسویه نشده</Badge>;
}

function DetailRow(props: { label: string; value: string; bold?: boolean }) {
  return (
    <div className="flex justify-between gap-3 text-sm">
      <span className="text-muted">{props.label}</span>
      {props.bold ? <b>{props.value}</b> : <span>{props.value}</span>}
    </div>
  );
}

export default function InvoicesPage() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Filter>("ALL");
  const [selectedId, setSelectedId] = useState<number | null>(null);

  useEffect(() => {
    listInvoices()
      .then((list) => {
        setInvoices(list);
        if (list.length > 0) setSelectedId(list[0].id);
      })
      .catch((e) => setError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  const shown = filter === "ALL" ? invoices : invoices.filter((i) => i.kind === filter);
  const selected = invoices.find((i) => i.id === selectedId);

  function pickFilter(key: Filter) {
    setFilter(key);
    const list = key === "ALL" ? invoices : invoices.filter((i) => i.kind === key);
    setSelectedId(list.length > 0 ? list[0].id : null);
  }

  let pieceText = "—";
  if (selected && selected.description) {
    pieceText = selected.description;
    if (selected.weight) pieceText += " · " + formatWeight(selected.weight) + " گرم";
    if (selected.carat) pieceText += " · " + selected.carat.toLocaleString("fa-IR") + " عیار";
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="فاکتورها"
        subtitle="فاکتورهای خرید و فروش"
        actions={
          <>
            <Link to="/sales/new" className={btnPrimary}>
              فروش جدید
            </Link>
            <Link to="/purchases/new" className={btnSecondary}>
              خرید جدید
            </Link>
          </>
        }
      />

      {error && (
        <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">{error}</div>
      )}

      <div className="flex flex-wrap items-start gap-4">
        <Card compact className="flex-[2] min-w-[420px] flex flex-col gap-4 overflow-x-auto">
          <div className="flex flex-wrap gap-2">
            {FILTERS.map((f) => (
              <button
                key={f.key}
                type="button"
                aria-pressed={filter === f.key}
                onClick={() => pickFilter(f.key)}
                className={
                  "px-4 py-2 rounded-full text-[13px] border " +
                  (filter === f.key
                    ? "bg-forest text-ivory border-forest"
                    : "bg-white text-espresso border-sand")
                }
              >
                {f.label}
              </button>
            ))}
          </div>

          {loading && <p className="text-sm text-muted">در حال بارگذاری...</p>}
          {!loading && shown.length === 0 && (
            <p className="text-sm text-muted py-6 text-center">فاکتوری یافت نشد.</p>
          )}

          {shown.length > 0 && (
            <table className="w-full min-w-[560px] border-collapse text-sm">
              <thead>
                <tr className="bg-ivory text-muted text-[13px] text-right">
                  <th className="px-3 py-2.5 font-medium">شماره</th>
                  <th className="px-3 py-2.5 font-medium">نوع</th>
                  <th className="px-3 py-2.5 font-medium">شخص</th>
                  <th className="px-3 py-2.5 font-medium">تاریخ</th>
                  <th className="px-3 py-2.5 font-medium">مبلغ (تومان)</th>
                  <th className="px-3 py-2.5 font-medium">وضعیت</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((inv) => (
                  <tr
                    key={inv.id}
                    onClick={() => setSelectedId(inv.id)}
                    className="border-b border-sand last:border-0 cursor-pointer"
                  >
                    <td className="px-3 py-3.5">
                      <button
                        type="button"
                        onClick={() => setSelectedId(inv.id)}
                        dir="ltr"
                        className={inv.id === selectedId ? "font-bold" : ""}
                      >
                        {inv.invoice_number}
                      </button>
                    </td>
                    <td className="px-3 py-3.5">{KIND_LABEL[inv.kind]}</td>
                    <td className="px-3 py-3.5">{inv.party_name}</td>
                    <td className="px-3 py-3.5">{formatDate(inv.created_at)}</td>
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

        <Card compact className="flex-1 min-w-[280px] flex flex-col gap-3.5">
          {selected ? (
            <>
              <h2 className="text-lg font-bold">
                جزئیات فاکتور <span dir="ltr">{selected.invoice_number}</span>
              </h2>
              <DetailRow label="نوع" value={KIND_LABEL[selected.kind]} />
              <DetailRow label="قطعه" value={pieceText} />
              <DetailRow
                label="قیمت روز ثبت‌شده"
                value={selected.gold_price ? formatToman(selected.gold_price) : "—"}
              />
              <DetailRow label="جمع کل" value={formatToman(selected.grand_total_toman)} bold />
              <div className="h-px bg-sand" />
              <div className="flex gap-3">
                <button type="button" disabled className={btnSecondary + " disabled:opacity-40"}>
                  ثبت اصلاحیه
                </button>
                <button type="button" disabled className={btnSecondary + " disabled:opacity-40"}>
                  ثبت مرجوعی
                </button>
              </div>
              <div className="text-xs text-muted leading-relaxed">
                فاکتور اصلی حذف نمی‌شود؛ اصلاحیه و مرجوعی به‌صورت سند جداگانه و مرتبط ثبت می‌شوند.
              </div>
            </>
          ) : (
            <p className="text-sm text-muted">یک فاکتور را انتخاب کنید.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
