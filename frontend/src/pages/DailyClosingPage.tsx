import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Decimal from "decimal.js";
import { USE_MOCK } from "../api/config";
import { listInvoices, type Invoice } from "../api/invoices";
import { listTodayPayments, type Payment } from "../api/payments";
import { listInventory, type InventoryItem } from "../api/inventory";
import {
  closeDay,
  getTodayClosingStatus,
  reopenDay,
  type ClosingSnapshot,
  type DailyClosing,
} from "../api/closing";
import { messageFor } from "../api/errors";
import { Badge, Card, PageHeader, btnPrimary, btnSecondary } from "../components/ui";
import { formatLongDate, formatTime, formatToman } from "../utils/format";

// دلایل آماده‌ی بازگشایی روز
const REASONS = [
  "ثبت معامله‌ی فراموش‌شده",
  "اصلاح اشتباه در یکی از فاکتورها",
  "ثبت دریافت یا پرداخت فراموش‌شده",
  "مغایرت در موجودی یا حساب",
];
const OTHER = "سایر";

function currentRole(): string {
  try {
    const u = JSON.parse(localStorage.getItem("user") ?? "null");
    return u && u.role ? String(u.role) : "";
  } catch {
    return "";
  }
}

function isToday(iso: string): boolean {
  return new Date(iso).toDateString() === new Date().toDateString();
}

function sum(list: string[]): Decimal {
  let total = new Decimal(0);
  for (const v of list) total = total.plus(v);
  return total;
}

// خلاصه‌ی امروز از روی داده‌ی Mock
// دریافت و پرداخت = پرداخت‌های ثبت‌شده + مبلغی که هنگام خود فاکتور تسویه شده
function buildSnapshot(
  invoices: Invoice[],
  payments: Payment[]
): ClosingSnapshot {
  const todays = invoices.filter((i) => isToday(i.created_at));
  const sales = todays.filter((i) => i.kind === "SALE");
  const buys = todays.filter((i) => i.kind === "PURCHASE");

  const todayPays = payments.filter((p) => isToday(p.created_at));
  // In live mode invoice.paid_amount already aggregates linked payments.
  // Adding it to the payments list would count the same transaction twice.
  const invoiceReceived = USE_MOCK ? sum(sales.map((i) => i.received_toman)) : new Decimal(0);
  const invoicePaid = USE_MOCK ? sum(buys.map((i) => i.received_toman)) : new Decimal(0);
  const received = sum(
    todayPays.filter((p) => p.direction === "RECEIVED").map((p) => p.amount_toman)
  ).plus(invoiceReceived);
  const paid = sum(
    todayPays.filter((p) => p.direction === "PAID").map((p) => p.amount_toman)
  ).plus(invoicePaid);

  const goldIn = sum(buys.map((i) => i.weight ?? "0"));
  const goldOut = sum(sales.map((i) => i.weight ?? "0"));

  return {
    purchase_count: buys.length,
    purchase_total: sum(buys.map((i) => i.grand_total_toman)).toString(),
    sale_count: sales.length,
    sale_total: sum(sales.map((i) => i.grand_total_toman)).toString(),
    received_total: received.toString(),
    paid_total: paid.toString(),
    rial_turnover: received.minus(paid).toString(),
    gold_turnover: goldIn.minus(goldOut).toString(),
    discrepancy: null,
  };
}

function Stat(props: {
  label: string;
  value: string;
  note: string;
  dark?: boolean;
}) {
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

export default function DailyClosingPage() {
  const keyRef = useRef(crypto.randomUUID());

  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [payments, setPayments] = useState<Payment[] | null>(null);
  const [items, setItems] = useState<InventoryItem[] | null>(null);
  const [closings, setClosings] = useState<DailyClosing[] | undefined>(undefined);
  const [serverPreview, setServerPreview] = useState<ClosingSnapshot | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [serverError, setServerError] = useState("");
  const [notice, setNotice] = useState("");
  const [reopenOpen, setReopenOpen] = useState(false);
  const [selectedReason, setSelectedReason] = useState("");
  const [note, setNote] = useState("");
  const [reopenError, setReopenError] = useState("");
  const [reopening, setReopening] = useState(false);

  useEffect(() => {
    if (USE_MOCK) {
      listInvoices().then(setInvoices).catch(() => setLoadFailed(true));
      listTodayPayments().then(setPayments).catch(() => setLoadFailed(true));
      listInventory().then(setItems).catch(() => setLoadFailed(true));
    }
    getTodayClosingStatus()
      .then(({ closing, preview }) => {
        setClosings(closing ? [closing] : []);
        setServerPreview(preview);
      })
      .catch(() => setLoadFailed(true));
  }, []);

  const today = formatLongDate();

  let live: ClosingSnapshot | null = serverPreview;
  if (USE_MOCK && invoices && payments && items) {
    live = buildSnapshot(invoices, payments);
  }

  // آخرین نسخه‌ی امروز؛ اگر «بسته‌شده» باشد یعنی روز الان بسته است
  const latest = closings && closings.length > 0 ? closings[0] : null;
  const current = latest && latest.status === "CLOSED" ? latest : null;
  const history = closings ? closings.filter((c) => c.status === "REOPENED") : [];

  // اگر روز بسته است، عدد ذخیره‌شده را نشان می‌دهیم نه محاسبه‌ی تازه
  const view: ClosingSnapshot | null = current ? current.snapshot : live;

  let cannotClose = saving;
  if (current !== null) cannotClose = true;
  if (!live) cannotClose = true;
  if (closings === undefined) cannotClose = true;

  const canReopen = currentRole() === "OWNER";

  async function handleClose() {
    if (!live) return;
    setServerError("");
    setNotice("");
    setSaving(true);
    try {
      await closeDay(live, keyRef.current);
      const status = await getTodayClosingStatus();
      setClosings(status.closing ? [status.closing] : []);
      setServerPreview(status.preview);
      // بستن بعدی (بعد از بازگشایی) باید کلید تازه داشته باشد
      keyRef.current = crypto.randomUUID();
    } catch (err) {
      // کلید عوض نمی‌شود تا تلاش دوباره، ثبت تکراری نسازد
      setServerError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  async function handleReopen() {
    setReopenError("");
    if (selectedReason === "") {
      setReopenError("یکی از دلایل را انتخاب کنید.");
      return;
    }
    if (selectedReason === OTHER && note.trim().length < 3) {
      setReopenError("برای گزینه‌ی «سایر» دلیل را بنویسید.");
      return;
    }
    let reason = selectedReason;
    if (note.trim() !== "") reason += " — " + note.trim();

    setReopening(true);
    try {
      await reopenDay(reason);
      const status = await getTodayClosingStatus();
      setClosings(status.closing ? [status.closing] : []);
      setServerPreview(status.preview);
      setReopenOpen(false);
      setSelectedReason("");
      setNote("");
      setNotice("روز بازگشایی شد. پس از انجام اصلاح، دوباره آن را ببندید.");
    } catch (err) {
      setReopenError(messageFor(err));
    } finally {
      setReopening(false);
    }
  }

  function cancelReopen() {
    setReopenOpen(false);
    setSelectedReason("");
    setNote("");
    setReopenError("");
  }

  function n(v: number): string {
    return v.toLocaleString("fa-IR");
  }

  let buttonText = "تأیید و بستن روز";
  if (saving) buttonText = "در حال ثبت...";
  if (current) buttonText = "روز بسته شده";

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="بستن روز"
        subtitle={today + " · بررسی اطلاعات ثبت‌شده امروز"}
      />

      {loadFailed && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">
          اطلاعات امروز به‌طور کامل دریافت نشد، پس بستن روز فعلاً ممکن نیست.
        </div>
      )}

      {current && (
        <div className="rounded-xl bg-[#DCE8DF] text-[#1F3A2C] p-4 text-sm">
          روز ساعت {formatTime(current.closed_at)} بسته شد و گزارش آن ذخیره شده است.
          اعداد زیر همان گزارش ذخیره‌شده است.
        </div>
      )}

      {notice && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">{notice}</div>
      )}

      <section className="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
        <Stat
          label="معاملات خرید"
          value={view ? n(view.purchase_count) : "—"}
          note={view ? "مجموع " + formatToman(view.purchase_total) : "—"}
        />
        <Stat
          label="معاملات فروش"
          value={view ? n(view.sale_count) : "—"}
          note={view ? "مجموع " + formatToman(view.sale_total) : "—"}
        />
        <Stat
          label="دریافت‌ها"
          value={view ? formatToman(view.received_total) : "—"}
          note="ریالی"
        />
        <Stat
          label="پرداخت‌ها"
          value={view ? formatToman(view.paid_total) : "—"}
          note="ریالی"
        />
      </section>

      <section className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4">
        <Stat
          dark
          label="گردش ریالی"
          value={view ? formatToman(view.rial_turnover) : "—"}
          note="دریافت منهای پرداخت"
        />
        <Stat
          dark
          label="گردش طلایی"
          value={
            view
              ? Number(view.gold_turnover).toLocaleString("fa-IR", {
                  maximumFractionDigits: 3,
                }) + " گرم"
              : "—"
          }
          note="ورودی منهای خروجی"
        />
        <div className="bg-white rounded-2xl px-6 py-5 shadow-card">
          <div className="text-[13px] text-muted">اختلاف‌های احتمالی</div>
          <div className="mt-2.5">
            {view?.discrepancy === true ? (
              <Badge tone="warning">اختلاف دارد</Badge>
            ) : view?.discrepancy === false ? (
              <Badge tone="success">بدون اختلاف</Badge>
            ) : (
              <Badge tone="neutral">بررسی‌نشده</Badge>
            )}
          </div>
          <div className="mt-2.5 text-[13px] text-muted">
            {view?.discrepancy === true
              ? "مغایرتی در اطلاعات ثبت‌شده شناسایی شده است. پیش از بستن روز بررسی کنید."
              : view?.discrepancy === false
                ? "موجودی با ثبت‌های امروز هم‌خوان است."
                : "سامانه هنوز کنترل خودکار مغایرت را انجام نمی‌دهد؛ موجودی را پیش از بستن روز دستی بررسی کنید."}
          </div>
        </div>
      </section>

      {current && reopenOpen && (
        <Card className="flex flex-col gap-4">
          <div>
            <h2 className="text-lg font-bold">بازگشایی روز</h2>
            <div className="mt-1 text-[13px] text-muted">
              گزارش فعلی پاک نمی‌شود و با دلیل بازگشایی در سابقه می‌ماند. دلیل را انتخاب کنید.
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {[...REASONS, OTHER].map((r) => (
              <button
                key={r}
                type="button"
                aria-pressed={selectedReason === r}
                onClick={() => setSelectedReason(r)}
                className={
                  "px-4 py-2 rounded-full text-[13px] border " +
                  (selectedReason === r
                    ? "bg-forest text-ivory border-forest"
                    : "bg-white text-espresso border-sand")
                }
              >
                {r}
              </button>
            ))}
          </div>

          <label className="block">
            <span className="block text-[13px] mb-1.5">
              {selectedReason === OTHER ? "توضیح دلیل (الزامی)" : "توضیح بیشتر (اختیاری)"}
            </span>
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="w-full min-h-[88px] px-3.5 py-2.5 rounded-xl border border-sand bg-white text-sm text-espresso outline-none focus:border-2 focus:border-forest"
            />
          </label>

          {reopenError && (
            <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">{reopenError}</div>
          )}

          <div className="flex gap-3">
            <button
              type="button"
              onClick={handleReopen}
              disabled={reopening}
              className={btnPrimary}
            >
              {reopening ? "در حال ثبت..." : "تأیید بازگشایی"}
            </button>
            <button type="button" onClick={cancelReopen} className={btnSecondary}>
              انصراف
            </button>
          </div>
        </Card>
      )}
      {serverError && (
        <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">{serverError}</div>
      )}

      <div className="bg-sand rounded-2xl px-6 py-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-base font-bold">ذخیره گزارش نهایی و بستن روز</div>
          <div className="mt-1 text-[13px] text-muted">
            پس از بستن روز، گزارش ذخیره می‌شود و ثبت‌های امروز قابل پیگیری می‌ماند.
          </div>
          {current && !canReopen && (
            <div className="mt-1 text-[13px] text-muted">
              فقط مالک می‌تواند روز را بازگشایی کند.
            </div>
          )}
        </div>
        <div className="flex flex-wrap gap-3">
          <Link to="/dashboard" className={btnSecondary}>
            بازگشت
          </Link>
          {current && canReopen && !reopenOpen && (
            <button
              type="button"
              onClick={() => setReopenOpen(true)}
              className={btnSecondary}
            >
              بازگشایی روز
            </button>
          )}
          <button
            type="button"
            onClick={handleClose}
            disabled={cannotClose}
            className={btnPrimary}
          >
            {buttonText}
          </button>
        </div>
      </div>

      {history.length > 0 && (
        <Card compact className="flex flex-col gap-3">
          <h2 className="text-lg font-bold">سابقه‌ی بازگشایی امروز</h2>
          {history.map((c) => (
            <div key={c.id} className="border-b border-sand last:border-0 pb-3 last:pb-0">
              <div className="text-sm">
                بسته‌شده ساعت {formatTime(c.closed_at)} · بازگشایی ساعت{" "}
                {c.reopened_at ? formatTime(c.reopened_at) : "—"}
              </div>
              <div className="mt-1 text-[13px] text-muted">
                دلیل: {c.reopen_reason ? c.reopen_reason : "—"}
              </div>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}