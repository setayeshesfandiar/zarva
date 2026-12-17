import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import Decimal from "decimal.js";
import { listAllParties, type Party } from "../api/parties";
import {
  METHODS,
  createPayment,
  listTodayPayments,
  type Direction,
  type Method,
  type Payment,
} from "../api/payments";
import { messageFor } from "../api/errors";
import {
  Card,
  Field,
  PageHeader,
  btnPrimary,
  btnSecondary,
  inputClass,
} from "../components/ui";
import {
  formatTime,
  formatToman,
  isPositiveInteger,
  normalizeNumber,
} from "../utils/format";

export default function PaymentsPage() {
  const [params] = useSearchParams();
  const keyRef = useRef(crypto.randomUUID());

  const [parties, setParties] = useState<Party[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [partyId, setPartyId] = useState(params.get("party") ?? "");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<Method>("CASH");

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    listAllParties()
      .then(setParties)
      .catch((e) => setLoadError(messageFor(e)));
  }, []);

  useEffect(() => {
    listTodayPayments()
      .then(setPayments)
      .catch((e) => setLoadError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  let recvTotal = new Decimal(0);
  let recvCount = 0;
  let paidTotal = new Decimal(0);
  let paidCount = 0;
  for (const p of payments) {
    if (p.direction === "RECEIVED") {
      recvTotal = recvTotal.plus(p.amount_toman);
      recvCount += 1;
    } else {
      paidTotal = paidTotal.plus(p.amount_toman);
      paidCount += 1;
    }
  }

  async function submit(direction: Direction) {
    setServerError("");
    setNotice("");

    const errs: Record<string, string> = {};
    if (partyId === "") errs.party = "شخص را انتخاب کنید";
    const a = normalizeNumber(amount);
    if (!isPositiveInteger(a)) errs.amount = "مبلغ معتبر وارد کنید";
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;

    const party = parties.find((p) => String(p.id) === partyId);
    if (!party) return;

    setSaving(true);
    try {
      await createPayment({
        direction: direction,
        partyId: party.id,
        partyName: party.full_name,
        amount: a,
        method: method,
        idempotencyKey: keyRef.current,
      });
      const verb = direction === "RECEIVED" ? "دریافت " : "پرداخت ";
      const prep = direction === "RECEIVED" ? " از " : " به ";
      setNotice(verb + formatToman(a) + " تومان" + prep + party.full_name + " ثبت شد.");
      setAmount("");
      keyRef.current = crypto.randomUUID();
      listTodayPayments()
        .then(setPayments)
        .catch(() => undefined);
    } catch (err) {
      // کلید Idempotency عوض نمی‌شود تا تلاش دوباره، ثبت تکراری نسازد
      setServerError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  function methodLabel(m?: Method): string {
    const found = METHODS.find((x) => x.value === m);
    return found ? found.label : "-";
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="پرداخت‌ها" subtitle="دریافت‌ها و پرداخت‌های ریالی" />

      {loadError && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">
          {loadError}
        </div>
      )}

      <section className="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4">
        <div className="bg-forest text-ivory rounded-2xl p-5 shadow-card">
            <div className="text-[13px] text-sand">دریافت‌های امروز</div>
          <div className="mt-2 text-[22px] font-bold">
            {formatToman(recvTotal.toString())}
          </div>
          <div className="mt-1 text-[13px] text-sand">
            {recvCount.toLocaleString("fa-IR")} مورد
          </div>
        </div>
        <div className="bg-white text-espresso rounded-2xl p-5 shadow-card">
          <div className="text-[13px] text-muted">پرداخت‌های امروز</div>
          <div className="mt-2 text-[22px] font-bold">
            {formatToman(paidTotal.toString())}
          </div>
          <div className="mt-1 text-[13px] text-muted">
            {paidCount.toLocaleString("fa-IR")} مورد
          </div>
        </div>
      </section>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit("RECEIVED");
        }}
        noValidate
        className="bg-white rounded-2xl p-6 shadow-card flex flex-col gap-4"
      >
        <h2 className="text-lg font-bold">ثبت دریافت یا پرداخت</h2>

        <div className="flex flex-wrap items-end gap-4">
          <div className="flex-[2] min-w-[200px] flex">
            <Field label="شخص" error={errors.party}>
              <select
                value={partyId}
                onChange={(e) => setPartyId(e.target.value)}
                className={inputClass}
              >
                <option value="">انتخاب شخص</option>
                {parties.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name}
                  </option>
                ))}
              </select>
            </Field>
          </div>

          <Field label="مبلغ (تومان)" error={errors.amount} className="min-w-[160px]">
            <input
              inputMode="numeric"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="مثلاً ۱۰٬۰۰۰٬۰۰۰"
              className={inputClass}
            />
          </Field>

          <Field label="روش" className="min-w-[160px]">
            <select
              value={method}
              onChange={(e) => setMethod(e.target.value as Method)}
              className={inputClass}
            >
              {METHODS.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
          </Field>

          <div className="flex gap-3">
            <button type="submit" disabled={saving} className={btnPrimary}>
              ثبت دریافت
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => submit("PAID")}
              className={btnSecondary + " disabled:opacity-50"}
            >
              ثبت پرداخت
            </button>
          </div>
        </div>

        {notice && (
          <div className="rounded-xl bg-[#DCE8DF] text-[#1F3A2C] p-3 text-sm">
            {notice}
          </div>
        )}
        {serverError && (
          <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">
            {serverError}
          </div>
        )}
      </form>

      <Card compact className="flex flex-col gap-3 overflow-x-auto">
        <h2 className="text-lg font-bold">سوابق امروز</h2>

        {loading && <p className="text-sm text-muted">در حال بارگذاری...</p>}

        {!loading && payments.length === 0 && (
          <p className="text-sm text-muted py-6 text-center">
            امروز هنوز دریافت یا پرداختی ثبت نشده است.
          </p>
        )}

        {payments.length > 0 && (
          <table className="w-full min-w-[560px] border-collapse text-sm">
            <thead>
              <tr className="bg-ivory text-muted text-[13px] text-right">
                <th className="px-3 py-2.5 font-medium">شماره</th>
                <th className="px-3 py-2.5 font-medium">نوع</th>
                <th className="px-3 py-2.5 font-medium">شخص</th>
                <th className="px-3 py-2.5 font-medium">مبلغ (تومان)</th>
                <th className="px-3 py-2.5 font-medium">روش</th>
                <th className="px-3 py-2.5 font-medium">ساعت</th>
              </tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id} className="border-b border-sand last:border-0">
                  <td className="px-3 py-3.5 text-right" dir="ltr">
                    {"P-" + p.id.toLocaleString("fa-IR", { useGrouping: false })}
                  </td>
                  <td className="px-3 py-3.5">
                    {p.direction === "RECEIVED" ? "دریافت" : "پرداخت"}
                  </td>
                  <td className="px-3 py-3.5">{p.party_name}</td>
                  <td className="px-3 py-3.5">{formatToman(p.amount_toman)}</td>
                  <td className="px-3 py-3.5">{methodLabel(p.method)}</td>
                  <td className="px-3 py-3.5">{formatTime(p.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}