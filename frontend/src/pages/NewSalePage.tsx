import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import Decimal from "decimal.js";
import { listGoldPrices } from "../api/goldPrice";
import { listParties, type Party } from "../api/parties";
import { listAvailableItems, type StockItem } from "../api/inventory";
import {
  createSale,
  previewSale,
  type SalePreviewApi,
  type SaleResult,
} from "../api/sales";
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
  formatLongDate,
  formatToman,
  isNonNegativeDecimal,
  isPercent,
  isValidCarat,
  isValidWeight,
  normalizeNumber,
} from "../utils/format";
import { defaultCarat, defaultWage } from "../api/settings";

function SummaryRow(props: { label: string; value: string }) {
  return (
    <div className="flex justify-between text-sm text-sand">
      <span>{props.label}</span>
      <span>{props.value}</span>
    </div>
  );
}

export default function NewSalePage() {
  const navigate = useNavigate();
  const keyRef = useRef(crypto.randomUUID());

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [price, setPrice] = useState("");
  const [parties, setParties] = useState<Party[]>([]);
  const [items, setItems] = useState<StockItem[]>([]);

  const [partyId, setPartyId] = useState("");
  const [itemId, setItemId] = useState("");
  const [weight, setWeight] = useState("");
  const [carat, setCarat] = useState(defaultCarat());
  const [wage, setWage] = useState(defaultWage());
  const [received, setReceived] = useState("0");
  const [previewState, setPreviewState] = useState<{
    key: string;
    totals: SalePreviewApi["totals"] | null;
    error: string;
  } | null>(null);

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState("");
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<SaleResult | null>(null);

  useEffect(() => {
    Promise.all([listGoldPrices(), listParties(), listAvailableItems()])
      .then(([prices, ps, its]) => {
        setPrice(prices.length > 0 ? prices[0].price_per_gram_toman : "");
        setParties(ps);
        setItems(its);
      })
      .catch((e) => setLoadError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  const today = formatLongDate();

  const normalizedWeight = normalizeNumber(weight);
  const normalizedWage = normalizeNumber(wage);
  const selectedItem = items.find((i) => String(i.id) === itemId);
  const previewKey = JSON.stringify([
    itemId,
    normalizedWeight,
    normalizedWage,
    price,
  ]);
  const previewInputIsValid =
    price !== "" &&
    Boolean(selectedItem) &&
    isValidWeight(normalizedWeight) &&
    isPercent(normalizedWage);

  useEffect(() => {
    if (!previewInputIsValid || !selectedItem) return;

    let cancelled = false;

    previewSale({
      productId: selectedItem.id,
      weight: normalizedWeight,
      wagePercent: normalizedWage,
    })
      .then((result) => {
        if (!cancelled) {
          setPreviewState({
            key: previewKey,
            totals: result.totals,
            error: "",
          });
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setPreviewState({
            key: previewKey,
            totals: null,
            error: messageFor(error),
          });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [
    normalizedWage,
    normalizedWeight,
    previewInputIsValid,
    previewKey,
    selectedItem,
  ]);

  const previewIsCurrent = previewState?.key === previewKey;
  const totals = previewIsCurrent ? previewState?.totals ?? null : null;
  const previewLoading = previewInputIsValid && !previewIsCurrent;
  const previewError = previewIsCurrent ? previewState?.error ?? "" : "";

  const receivedValue = normalizeNumber(received);
  let remaining = "";
  let status: "none" | "partial" | "full" = "none";
  if (totals && isNonNegativeDecimal(receivedValue)) {
    const rest = new Decimal(totals.total_amount).minus(receivedValue);
    remaining = rest.toDecimalPlaces(0).toString();
    if (rest.lte(0)) status = "full";
    else if (new Decimal(receivedValue).gt(0)) status = "partial";
  }

  function handleItemChange(id: string) {
    setItemId(id);
    const item = items.find((i) => String(i.id) === id);
    if (item) {
      setWeight(item.weight_grams);
      setCarat(String(item.carat));
    }
  }

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    if (partyId === "") e.party = "مشتری را انتخاب کنید";
    if (itemId === "") e.item = "قطعه را انتخاب کنید";
    if (!isValidWeight(normalizeNumber(weight))) e.weight = "وزن معتبر وارد کنید";
    if (!isValidCarat(normalizeNumber(carat))) e.carat = "عیار معتبر نیست";
    if (!isPercent(normalizeNumber(wage))) e.wage = "درصد اجرت نامعتبر است";
    if (!isNonNegativeDecimal(receivedValue)) {
      e.received = "مبلغ نامعتبر است";
    } else if (totals && new Decimal(receivedValue).gt(totals.total_amount)) {
      e.received = "مبلغ دریافتی بیشتر از جمع کل است";
    }
    return e;
  }

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault();
    setServerError("");
    const errs = validate();
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;
    if (!totals) {
      setServerError(
        previewError || "برای ثبت فاکتور، ابتدا پیش‌نمایش مبلغ باید محاسبه شود."
      );
      return;
    }

    const item = items.find((i) => String(i.id) === itemId);
    const party = parties.find((p) => String(p.id) === partyId);
    if (!item || !party) return;

    setSaving(true);
    try {
      const result = await createSale({
        partyId: party.id,
        partyName: party.full_name,
        productId: item.id,
        description: item.name + " " + item.code,
        carat: Number(normalizeNumber(carat)),
        weight: normalizeNumber(weight),
        wagePercent: normalizeNumber(wage),
        goldPrice: price,
        received: receivedValue,
        previewTotal: totals.total_amount,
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
    setPartyId("");
    setItemId("");
    setWeight("");
    setCarat(defaultCarat());
    setWage(defaultWage());
    setReceived("0");
    setPreviewState(null);
    setErrors({});
    setServerError("");
    setDone(null);
    listAvailableItems().then(setItems).catch(() => undefined);
  }

  if (loading) return <p className="p-8">در حال بارگذاری...</p>;

  if (done) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="فاکتور فروش جدید" subtitle={today} />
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
      <PageHeader title="فاکتور فروش جدید" subtitle={today} />

      {loadError && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">
          {loadError}
        </div>
      )}

      {price === "" && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">
          قیمت روز ثبت نشده است. ابتدا{" "}
          <Link to="/gold-price" className="underline font-medium">
            قیمت روز را ثبت کنید
          </Link>
          .
        </div>
      )}

      <div className="flex flex-wrap items-start gap-5">
        <section className="flex-[2] min-w-[420px] bg-white rounded-2xl p-6 shadow-card flex flex-col gap-4">
          <h2 className="text-lg font-bold">مشخصات معامله</h2>

          <div className="flex flex-wrap gap-4">
            <Field label="مشتری" error={errors.party} className="min-w-[200px]">
              <select
                value={partyId}
                onChange={(e) => setPartyId(e.target.value)}
                className={inputClass}
              >
                <option value="">انتخاب مشتری</option>
                {parties.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="قطعه از موجودی" error={errors.item} className="min-w-[200px]">
              <select
                value={itemId}
                onChange={(e) => handleItemChange(e.target.value)}
                className={inputClass}
              >
                <option value="">جست‌وجو یا انتخاب قطعه</option>
                {items.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.code} · {i.name}
                  </option>
                ))}
              </select>
            </Field>
          </div>

          <div className="flex flex-wrap gap-4">
            <Field label="وزن (گرم)" error={errors.weight} className="min-w-[120px]">
              <input
                inputMode="decimal"
                value={weight}
                onChange={(e) => setWeight(e.target.value)}
                className={inputClass}
              />
            </Field>
            <Field label="عیار" error={errors.carat} className="min-w-[120px]">
              <input
                readOnly
                value={carat}
                className="w-full h-11 px-3.5 rounded-xl border border-sand bg-ivory text-sm text-espresso outline-none"
              />
            </Field>
            <Field label="اجرت (درصد)" error={errors.wage} className="min-w-[120px]">
              <input
                inputMode="decimal"
                value={wage}
                onChange={(e) => setWage(e.target.value)}
                className={inputClass}
              />
            </Field>
            <Field label="قیمت روز هر گرم (تومان)" className="min-w-[160px]">
              <input
                readOnly
                value={price === "" ? "" : formatToman(price)}
                className="w-full h-11 px-3.5 rounded-xl border border-sand bg-ivory text-sm text-espresso outline-none"
              />
            </Field>
          </div>

          <h2 className="text-lg font-bold mt-1.5">تسویه</h2>
          <div className="flex flex-wrap gap-4">
            <Field label="مبلغ دریافتی (تومان)" error={errors.received} className="min-w-[200px]">
              <input
                inputMode="numeric"
                value={received}
                onChange={(e) => setReceived(e.target.value)}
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
              value={previewLoading ? "در حال محاسبه..." : totals ? formatToman(totals.subtotal) : "—"}
            />
            <SummaryRow
              label="اجرت"
              value={totals ? formatToman(totals.wage_total) : "—"}
            />
            <SummaryRow
              label="سود محاسباتی فاکتور"
              value={totals ? formatToman(totals.profit_total) : "—"}
            />
            <SummaryRow
              label="مالیات"
              value={totals ? formatToman(totals.tax_total) : "—"}
            />
            {previewError && <div className="text-xs text-red-200">{previewError}</div>}
            <div className="h-px bg-gold" />
            <div className="flex justify-between text-lg font-bold">
              <span>جمع کل</span>
              <span>{totals ? formatToman(totals.total_amount) : "—"}</span>
            </div>
            <SummaryRow
              label="دریافتی"
              value={isNonNegativeDecimal(receivedValue) ? formatToman(receivedValue) : "—"}
            />
            <div className="flex justify-between text-sm">
              <span>مانده بدهی مشتری</span>
              <b>{remaining === "" ? "—" : formatToman(remaining)}</b>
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
              disabled={saving || price === ""}
              className={btnPrimary + " flex-[2] h-12"}
            >
              {saving ? "در حال ثبت..." : "ثبت نهایی فاکتور"}
            </button>
          </div>

          <div className="text-xs text-muted leading-relaxed">
            با ثبت نهایی، موجودی قطعه و حساب ریالی و طلایی مشتری هم‌زمان
            به‌روزرسانی می‌شود.
          </div>
        </aside>
      </div>
    </form>
  );
}
