import { useEffect, useState } from "react";
import {
  CATEGORY_LABEL,
  listInventory,
  type Category,
  type InventoryItem,
  type ItemStatus,
} from "../api/inventory";
import { messageFor } from "../api/errors";
import { Badge, Card, PageHeader, btnPrimary } from "../components/ui";
import { formatDate, formatWeight, normalizeNumber } from "../utils/format";
import { Link } from "react-router-dom";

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
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Filter>("ALL");
  const [search, setSearch] = useState("");

  useEffect(() => {
    listInventory()
      .then(setItems)
      .catch((e) => setError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  const shown = items.filter(
    (i) => (filter === "ALL" || i.category === filter) && matches(i, search)
  );

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="موجودی"
        subtitle="مشاهده و پیگیری قطعات"
        actions={
          <button
            type="button"
            disabled
            title="روش ثبت قطعه هنوز نهایی نشده است"
            className={btnPrimary}
          >
            ثبت قطعه جدید
          </button>
        }
      />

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
                <th className="px-3 py-2.5 font-medium">وزن (گرم)</th>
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