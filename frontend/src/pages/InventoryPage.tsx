import { useEffect, useState, type FormEvent } from "react";
import {
  CATEGORY_LABEL,
  listInventory,
  createOpeningBalance,
  type Category,
  type InventoryItem,
  type ItemStatus,
} from "../api/inventory";
import { messageFor } from "../api/errors";
import { Badge, Card, PageHeader, btnPrimary } from "../components/ui";
import { formatDate, formatWeight, normalizeNumber } from "../utils/format";
import { Link, useOutletContext } from "react-router-dom";
import type { User } from "../api/auth";

type Filter = "ALL" | Category;

const FILTERS: { key: Filter; label: string }[] = [
  { key: "ALL", label: "همه" },
  { key: "NEW_GOLD", label: "طلای نو" },
  { key: "USED_GOLD", label: "دست دوم" },
  { key: "BROKEN_GOLD", label: "شکسته" },
  { key: "MELTED_GOLD", label: "آب‌شده" },
  { key: "COIN", label: "سکه" },
  { key: "BULLION", label: "شمش" },
  { key: "OTHER", label: "سایر" },
];

function StatusBadge({ status }: { status: ItemStatus }) {
  if (status === "AVAILABLE") return <Badge tone="success">موجود</Badge>;
  if (status === "SOLD") return <Badge tone="warning">فروخته‌شده</Badge>;
  return <Badge>بازگشتی</Badge>;
}

function matches(i: InventoryItem, q: string): boolean {
  if (q.trim() === "") return true;
  const text = (
    i.code +
    " " +
    CATEGORY_LABEL[i.category] +
    " " +
    i.weight_grams +
    " " +
    i.carat
  ).toLowerCase();
  if (text.includes(q.trim().toLowerCase())) return true;
  const digits = normalizeNumber(q);
  if (digits !== "" && text.includes(digits)) return true;
  return false;
}

export default function InventoryPage() {
  const user = useOutletContext<User>();
  const isOwner = user.role === "OWNER";
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Filter>("ALL");
  const [search, setSearch] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState<Category>("NEW_GOLD");
  const [weight, setWeight] = useState("");
  const [purity, setPurity] = useState("750");
  const [quantity, setQuantity] = useState("1");

  useEffect(() => {
    listInventory()
      .then(setItems)
      .catch((e) => setError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  async function submitNewItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      await createOpeningBalance({
        name: name.trim(),
        category,
        weight_grams: weight,
        purity: Number(purity),
        quantity: Number(quantity),
      });
      const refreshed = await listInventory();
      setItems(refreshed);
      setName("");
      setWeight("");
      setPurity("750");
      setQuantity("1");
      setShowCreate(false);
    } catch (e) {
      setError(messageFor(e));
    } finally {
      setSaving(false);
    }
  }

  const shown = items.filter(
    (i) => (filter === "ALL" || i.category === filter) && matches(i, search)
  );

  function exportCsv() {
    const escapeCell = (value: string | number) =>
      '"' + String(value).replace(/"/g, '""') + '"';
    const rows = [
      ["شناسه", "دسته‌بندی", "وزن هر قطعه (گرم)", "تعداد موجود", "عیار", "تاریخ ثبت", "وضعیت"],
      ...shown.map((item) => [
        item.code,
        CATEGORY_LABEL[item.category],
        item.weight_grams,
        item.available_quantity ?? (item.status === "AVAILABLE" ? 1 : 0),
        item.carat,
        item.created_at,
        item.status,
      ]),
    ];
    const csv = "\uFEFF" + rows.map((row) => row.map(escapeCell).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "zarva-inventory.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="موجودی"
        subtitle="مشاهده و پیگیری قطعات"
        actions={
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={exportCsv} className="rounded-xl border border-sand px-4 py-2.5 text-sm font-medium">
              خروجی CSV
            </button>
            {isOwner && <button
              type="button"
              onClick={() => setShowCreate((value) => !value)}
              className={btnPrimary}
            >
              {showCreate ? "بستن فرم" : "ثبت موجودی اولیه"}
            </button>}
          </div>
        }
      />

      {isOwner && showCreate && (
        <Card compact>
          <form onSubmit={submitNewItem} className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <label className="flex flex-col gap-1.5 text-sm">
              نام یا شرح قطعه
              <input required maxLength={150} value={name} onChange={(e) => setName(e.target.value)} className="h-11 rounded-xl border border-sand px-3" placeholder="مثلاً انگشتر طلای ۱۸ عیار" />
            </label>
            <label className="flex flex-col gap-1.5 text-sm">
              دسته‌بندی
              <select value={category} onChange={(e) => setCategory(e.target.value as Category)} className="h-11 rounded-xl border border-sand px-3">
                {FILTERS.filter((f) => f.key !== "ALL").map((f) => <option key={f.key} value={f.key}>{f.label}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1.5 text-sm">
              وزن هر قطعه (گرم)
              <input required type="number" min="0.001" step="0.001" value={weight} onChange={(e) => setWeight(e.target.value)} className="h-11 rounded-xl border border-sand px-3" />
            </label>
            <label className="flex flex-col gap-1.5 text-sm">
              خلوص (از ۱۰۰۰؛ طلای ۱۸ عیار = ۷۵۰)
              <input required type="number" min="1" max="1000" step="1" value={purity} onChange={(e) => setPurity(e.target.value)} className="h-11 rounded-xl border border-sand px-3" />
            </label>
            <label className="flex flex-col gap-1.5 text-sm">
              تعداد
              <input required type="number" min="1" step="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} className="h-11 rounded-xl border border-sand px-3" />
            </label>
            <div className="flex items-end">
              <button type="submit" disabled={saving} className={btnPrimary}>
                {saving ? "در حال ثبت..." : "ثبت موجودی"}
              </button>
            </div>
          </form>
        </Card>
      )}

      {error && (
        <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">{error}</div>
      )}

      <Card compact className="flex flex-col gap-4 overflow-x-auto">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex-1 min-w-[240px]">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="جست‌وجوی شناسه یا مشخصات قطعه"
              className="w-full h-11 px-3.5 rounded-xl border border-sand bg-ivory text-sm text-espresso outline-none focus:border-2 focus:border-forest"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            {FILTERS.map((f) => (
              <button
                key={f.key}
                type="button"
                aria-pressed={filter === f.key}
                onClick={() => setFilter(f.key)}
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
        </div>

        {loading && <p className="text-sm text-muted">در حال بارگذاری...</p>}

        {!loading && shown.length === 0 && (
          <p className="text-sm text-muted py-6 text-center">قطعه‌ای یافت نشد.</p>
        )}

        {shown.length > 0 && (<table className="w-full min-w-[560px] border-collapse text-sm">
            <thead>
              <tr className="bg-ivory text-muted text-[13px] text-right">
                <th className="px-3 py-2.5 font-medium">شناسه</th>
                <th className="px-3 py-2.5 font-medium">نوع</th>
                <th className="px-3 py-2.5 font-medium">وزن هر قطعه</th>
                <th className="px-3 py-2.5 font-medium">تعداد موجود</th>
                <th className="px-3 py-2.5 font-medium">عیار</th>
                <th className="px-3 py-2.5 font-medium">تاریخ ثبت</th>
                <th className="px-3 py-2.5 font-medium">وضعیت</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((i) => (
                <tr key={i.id} className="border-b border-sand last:border-0">
                  <td className="px-3 py-3.5 text-right" dir="ltr">
                    <Link to={"/inventory/" + i.id} className="text-forest font-medium">
                      {i.code}
                    </Link>
                  </td>
                  <td className="px-3 py-3.5">{CATEGORY_LABEL[i.category]}</td>
                  <td className="px-3 py-3.5">{formatWeight(i.weight_grams)}</td>
                  <td className="px-3 py-3.5">{(i.available_quantity ?? (i.status === "AVAILABLE" ? 1 : 0)).toLocaleString("fa-IR")}</td>
                  <td className="px-3 py-3.5">{i.carat.toLocaleString("fa-IR")}</td>
                  <td className="px-3 py-3.5">{formatDate(i.created_at)}</td>
                  <td className="px-3 py-3.5">
                    <StatusBadge status={i.status} />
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