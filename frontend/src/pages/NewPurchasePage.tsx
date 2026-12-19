import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import Decimal from "decimal.js";
import { listSuppliers, type Party } from "../api/parties";
import { CATEGORIES, createPurchase, previewPurchase, type PurchaseResult } from "../api/purchases";
import { messageFor } from "../api/errors";
import {
  Badge,
  Card,
  Field,
  PageHeader,
  btnPrimary,
  btnSecondary,
  inputClass,
} from "../components/ui";
import {
  formatToman,
  isNonNegativeDecimal,
  isPositiveInteger,
  isValidCarat,
  isValidWeight,
  normalizeNumber,
} from "../utils/format";
import { defaultCarat } from "../api/settings";
import { formatLongDate } from "../utils/format";

function SummaryRow(props: { label: string; value: string }) {
  return (
    <div className="flex justify-between text-sm text-sand">
      <span>{props.label}</span>
      <span>{props.value}</span>
    </div>
  );
}

export default function NewPurchasePage() {
  const navigate = useNavigate();
  const keyRef = useRef(crypto.randomUUID());

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [suppliers, setSuppliers] = useState<Party[]>([]);

  const [supplierId, setSupplierId] = useState("");
  const [category, setCategory] = useState("");
  const [weight, setWeight] = useState("");
  const [carat, setCarat] = useState(defaultCarat());
  const [price, setPrice] = useState("");
  const [preview, setPreview] = useState<{
    key: string;
    total: string;
    error: string;
  } | null>(null);
  const [paid, setPaid] = useState("0");

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState("");
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<PurchaseResult | null>(null);

  useEffect(() => {
    listSuppliers()
      .then(setSuppliers)
      .catch((e) => setLoadError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  const today = formatLongDate();

  const normalizedWeight = normalizeNumber(weight);
  const normalizedCarat = normalizeNumber(carat);
  const normalizedPrice = normalizeNumber(price);
  const categoryInfo = CATEGORIES.find((item) => item.value === category);
  const previewKey = JSON.stringify([
    category,
    normalizedWeight,
    normalizedCarat,
    normalizedPrice,
  ]);
  const previewInputIsValid =
    Boolean(categoryInfo) &&
    isValidWeight(normalizedWeight) &&
    isValidCarat(normalizedCarat) &&
    (price.trim() === "" || isPositiveInteger(normalizedPrice));

  useEffect(() => {
    if (!previewInputIsValid || !categoryInfo) return;

    let cancelled = false;

    previewPurchase({
      category: categoryInfo.value,
      categoryLabel: categoryInfo.label,
      carat: Number(normalizedCarat),
      weight: normalizedWeight,
      ...(price.trim() !== "" ? { purchasePricePerGram: normalizedPrice } : {}),
    })
      .then((result) => {
        if (!cancelled) {
          setPreview({
            key: previewKey,
            total: result.totals.total_amount,
            error: "",
          });
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setPreview({ key: previewKey, total: "", error: messageFor(error) });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [
    categoryInfo,
    normalizedCarat,
    normalizedPrice,
    normalizedWeight,
    previewInputIsValid,
    previewKey,
    price,
  ]);

  const previewIsCurrent = preview?.key === previewKey;
  const total = previewIsCurrent && preview?.total ? preview.total : null;
  const previewLoading = previewInputIsValid && !previewIsCurrent;
  const previewError = previewIsCurrent ? preview?.error ?? "" : "";

  const paidValue = normalizeNumber(paid);
  let remaining = "";
  let status: "none" | "partial" | "full" = "none";
  if (total && isNonNegativeDecimal(paidValue)) {
    const rest = new Decimal(total).minus(paidValue);
    remaining = rest.toDecimalPlaces(0).toString();
    if (rest.lte(0)) status = "full";
    else if (new Decimal(paidValue).gt(0)) status = "partial";
  }

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    if (supplierId === "") e.supplier = "فروشنده را انتخاب کنید";
    if (category === "") e.category = "نوع طلا را انتخاب کنید";
    if (!isValidWeight(normalizeNumber(weight))) e.weight = "وزن معتبر وارد کنید";
    if (!isValidCarat(normalizeNumber(carat))) e.carat = "عیار معتبر نیست";
    if (price.trim() !== "" && !isPositiveInteger(normalizeNumber(price))) {
      e.price = "قیمت باید عدد صحیح و بزرگ‌تر از صفر باشد";
    }
    if (!isNonNegativeDecimal(paidValue)) {
      e.paid = "مبلغ نامعتبر است";
    } else if (total && new Decimal(paidValue).gt(total)) {
      e.paid = "مبلغ پرداختی بیشتر از جمع کل است";
    }
    return e;
  }

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault();
    setServerError("");
    const errs = validate();
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;
    if (!total) {
      setServerError(previewError || "برای ثبت فاکتور، ابتدا پیش‌نمایش مبلغ باید محاسبه شود.");
      return;
    }

    const supplier = suppliers.find((p) => String(p.id) === supplierId);
    const cat = CATEGORIES.find((c) => c.value === category);
    if (!supplier) return;
    if (!cat) return;

    setSaving(true);
    try {
      const result = await createPurchase({
        partyId: supplier.id,partyName: supplier.full_name,
        category: cat.value,
        categoryLabel: cat.label,
        carat: Number(normalizeNumber(carat)),
        weight: normalizeNumber(weight),
        ...(price.trim() !== ""
          ? { purchasePricePerGram: normalizeNumber(price) }
          : {}),
        paid: paidValue,
        total: total,
        idempotencyKey: keyRef.current,
      });
      setDone(result);
    } catch (err) {
      // کلید Idempotency عوض نمی‌شود تا تلاش دوباره، فاکتور تکراری نسازد
      setServerError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  function resetForm() {
    keyRef.current = crypto.randomUUID();
    setSupplierId("");
    setCategory("");
    setWeight("");
    setCarat(defaultCarat());
    setPrice("");
    setPaid("0");
    setErrors({});
    setServerError("");
    setDone(null);
  }

  if (loading) return <p className="p-8">در حال بارگذاری...</p>;

  if (done) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="فاکتور خرید جدید" subtitle={today} />
        <Card accent>
          <div className="text-lg font-bold">فاکتور با موفقیت ثبت شد</div>
          <p className="mt-2 text-sm text-muted">
            شماره فاکتور: {done.invoice_number} · جمع کل:{" "}
            {formatToman(done.grand_total_toman)} تومان
          </p>
          {done.paymentWarning && (
            <div className="mt-3 rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-3 text-sm">
              فاکتور ثبت و نهایی شد، اما ثبت پرداخت از سرور تأیید نشد. قبل از ثبت دوباره، وضعیت تسویهٔ همین فاکتور را بررسی کنید.
            </div>
          )}
          <div className="mt-4 flex gap-3">
            <Link to="/invoices" className={btnSecondary}>
              مشاهده فاکتورها
            </Link>
            <button onClick={resetForm} className={btnPrimary}>
              فاکتور جدید
            </button>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-6">
      <PageHeader title="فاکتور خرید جدید" subtitle={today} />

      {loadError && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">
          {loadError}
        </div>
      )}

      <div className="flex flex-wrap items-start gap-5">
        <section className="flex-[2] min-w-[420px] bg-white rounded-2xl p-6 shadow-card flex flex-col gap-[18px]">
          <h2 className="text-lg font-bold">مشخصات معامله</h2>

          <div className="flex flex-wrap gap-4">
            <Field label="فروشنده" error={errors.supplier} className="min-w-[200px]">
              <select
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
                className={inputClass}
              >
                <option value="">انتخاب فروشنده</option>
                {suppliers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="نوع طلا" error={errors.category} className="min-w-[200px]">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className={inputClass}
              >
                <option value="">انتخاب نوع طلا</option>
                {CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </Field>
          </div>

          <div className="flex flex-wrap gap-4">
            <Field label="وزن (گرم)" error={errors.weight} className="min-w-[160px]">
              <input
                inputMode="decimal"
                value={weight}
                onChange={(e) => setWeight(e.target.value)}
                className={inputClass}
              />
            </Field>
            <Field label="عیار" error={errors.carat} className="min-w-[160px]">
              <input
                inputMode="numeric"
                value={carat}onChange={(e) => setCarat(e.target.value)}
                className={inputClass}
              />
            </Field>
            <Field
              label="قیمت خرید هر گرم (تومان)"
              error={errors.price}
              className="min-w-[160px]"
            >
              <input
                inputMode="numeric"
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                placeholder="خالی = استفاده از نرخ روز"
                className={inputClass}
              />
            </Field>
          </div>

          <div className="text-xs text-muted">
            قیمت هر گرم اختیاری است؛ اگر وارد نشود، نرخ روز طلا مبنای محاسبه خواهد بود.
          </div>
          <div className="text-xs text-muted">
            شناسه یکتا و شناسنامه دیجیتال قطعه پس از ثبت نهایی ساخته می‌شود.
          </div>

          <h2 className="text-lg font-bold">تسویه</h2>
          <div className="flex flex-wrap gap-4">
            <Field label="مبلغ پرداختی (تومان)" error={errors.paid} className="min-w-[200px]">
              <input
                inputMode="numeric"
                value={paid}
                onChange={(e) => setPaid(e.target.value)}
                className={inputClass}
              />
            </Field>
            <div className="flex-1 min-w-[200px]">
              <div className="text-[13px] mb-1.5">وضعیت تسویه</div>
              <div className="h-11 flex items-center">
                {status === "full" && <Badge tone="success">تسویه‌شده</Badge>}
                {status === "partial" && <Badge tone="warning">تسویه ناقص</Badge>}
                {status === "none" && <Badge>تسویه نشده</Badge>}
              </div>
            </div>
          </div>
        </section>

        <aside className="flex-1 min-w-[280px] flex flex-col gap-4">
          <div className="bg-forest text-ivory rounded-2xl p-6 flex flex-col gap-3.5">
            <div className="text-base font-bold">خلاصه فاکتور</div>
            <SummaryRow
              label="ارزش طلا"
              value={previewLoading ? "در حال محاسبه..." : total ? formatToman(total) : "—"}
            />
            {previewError && <div className="text-xs text-red-200">{previewError}</div>}
            <div className="h-px bg-gold" />
            <div className="flex justify-between text-lg font-bold">
              <span>جمع کل</span>
              <span>{total ? formatToman(total) : "—"}</span>
            </div>
            <SummaryRow
              label="پرداختی"
              value={isNonNegativeDecimal(paidValue) ? formatToman(paidValue) : "—"}
            />
            <div className="flex justify-between text-sm">
              <span>مانده بدهی به فروشنده</span>
              <span>{remaining === "" ? "—" : formatToman(remaining)}</span>
            </div>
          </div>

          {serverError && (
            <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">
              {serverError}
            </div>
          )}

          <div className="flex gap-3">
            <button
              type="button"
              onClick={() => navigate("/dashboard")}
              className={btnSecondary + " flex-1 h-12"}
            >
              انصراف
            </button>
            <button
              type="submit"
              disabled={saving}
              className={btnPrimary + " flex-[2] h-12"}
            >
              {saving ? "در حال ثبت..." : "ثبت نهایی فاکتور"}
            </button>
          </div>

          <div className="text-xs text-muted leading-relaxed">
            با ثبت نهایی، موجودی و حساب ریالی و طلایی فروشنده هم‌زمان به‌روزرسانی می‌شود.
          </div>
        </aside>
      </div>
    </form>
  );
}