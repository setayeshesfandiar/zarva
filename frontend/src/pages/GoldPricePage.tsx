import { useEffect, useState, type FormEvent } from "react";
import { useOutletContext } from "react-router-dom";
import type { User } from "../api/auth";
import { createGoldPrice, listGoldPrices, type GoldPrice } from "../api/goldPrice";
import { Badge, Card, PageHeader, btnPrimary, inputClass } from "../components/ui";
import {
  formatDate,
  formatTime,
  formatToman,
  isPositiveInteger,
  normalizeNumber,
} from "../utils/format";

export default function GoldPricePage() {
  const user = useOutletContext<User>();
  const isOwner = user.role === "OWNER";
  const [prices, setPrices] = useState<GoldPrice[]>([]);
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    listGoldPrices()
      .then(setPrices)
      .catch(() => setError("دریافت قیمت‌ها ناموفق بود."));
  }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const value = normalizeNumber(input);
    if (!isPositiveInteger(value)) {
      setError("قیمت باید یک عدد مثبت باشد.");
      return;
    }
    setSaving(true);
    try {
      await createGoldPrice(value);
      setPrices(await listGoldPrices());
      setInput("");
    } catch {
      setError("ثبت قیمت ناموفق بود. دوباره تلاش کنید.");
    } finally {
      setSaving(false);
    }
  }

  const active = prices.length > 0 ? prices[0] : null;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="قیمت طلا" subtitle={isOwner ? "مشاهده و ثبت قیمت روز" : "مشاهده قیمت و تاریخچه"} />

      {isOwner && <Card accent>
        <form
          onSubmit={handleSubmit}
          className="flex flex-wrap items-end gap-6"
        >
          <div className="flex-1 min-w-[200px]">
            <div className="text-[13px] text-muted">
              قیمت فعال هر گرم طلای ۱۸ عیار
            </div>
            <div className="mt-1.5 text-[28px] font-bold">
              {active ? formatToman(active.price_per_gram_toman) : "—"}{" "}
              <span className="text-sm font-normal text-muted">تومان</span>
            </div>
          </div>

          <div className="flex-1 min-w-[220px]">
            <label htmlFor="price" className="block text-[13px] mb-1.5">
              قیمت جدید (تومان)
            </label>
            <input
              id="price"
              inputMode="numeric"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="مثلاً ۷٬۵۵۰٬۰۰۰"
              className={inputClass}
            />
          </div>

          <button type="submit" disabled={saving} className={btnPrimary}>
            {saving ? "در حال ثبت..." : "ثبت قیمت"}
          </button>
        </form>
        {error && <p className="mt-3 text-sm text-red-700">{error}</p>}
      </Card>}

      <div className="text-[13px] text-muted">
        قیمت هر معامله هنگام ثبت در سابقه همان معامله نگه داشته می‌شود و با
        تغییر قیمت روز عوض نمی‌شود.
      </div>

      <Card compact className="flex flex-col gap-3 overflow-x-auto">
        <h2 className="text-lg font-bold">تاریخچه قیمت‌ها</h2>
        <table className="w-full min-w-[560px] border-collapse text-sm">
          <thead>
            <tr className="bg-ivory text-muted text-[13px] text-right">
              <th className="px-3 py-2.5 font-medium">تاریخ</th>
              <th className="px-3 py-2.5 font-medium">ساعت</th>
              <th className="px-3 py-2.5 font-medium">قیمت (تومان)</th>
              <th className="px-3 py-2.5 font-medium">وضعیت</th>
            </tr>
          </thead>
          <tbody>
            {prices.map((p, i) => (
              <tr key={p.id} className="border-b border-sand last:border-0">
                <td className="px-3 py-3.5">{formatDate(p.effective_at)}</td>
                <td className="px-3 py-3.5">{formatTime(p.effective_at)}</td>
                <td className="px-3 py-3.5">
                  {formatToman(p.price_per_gram_toman)}
                </td>
                <td className="px-3 py-3.5">
                  {i === 0 ? (
                    <Badge tone="success">فعال</Badge>
                  ) : (
                    <Badge>قبلی</Badge>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}