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
  listBankCards,
  listDepositSubmissions,
  createDepositSubmission,
  createBankCard,
  deactivateBankCard,
  reviewDepositSubmission,
  type BankCard,
  type DepositSubmission,
} from "../api/payments";
import { getMe } from "../api/auth";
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
  const [userRole, setUserRole] = useState("");
  const [bankCards, setBankCards] = useState<BankCard[]>([]);
  const [deposits, setDeposits] = useState<DepositSubmission[]>([]);
  const [bankName, setBankName] = useState("");
  const [cardholderName, setCardholderName] = useState("");
  const [cardNumber, setCardNumber] = useState("");
  const [defaultCard, setDefaultCard] = useState(false);
  const [selectedBankCard, setSelectedBankCard] = useState("");
  const [trackingCode, setTrackingCode] = useState("");
  const [depositNotes, setDepositNotes] = useState("");
  const [receipt, setReceipt] = useState<File | null>(null);

  useEffect(() => {
    listAllParties()
      .then(setParties)
      .catch((e) => setLoadError(messageFor(e)));
  }, []);

  useEffect(() => {
    getMe().then((user) => setUserRole(user.role)).catch(() => undefined);
    listBankCards()
      .then((items) => {
        setBankCards(items);
        const preferred = items.find((item) => item.is_default && item.is_active) ?? items.find((item) => item.is_active);
        if (preferred) setSelectedBankCard(String(preferred.id));
      })
      .catch((e) => setLoadError(messageFor(e)));
    listDepositSubmissions().then(setDeposits).catch((e) => setLoadError(messageFor(e)));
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
      if (direction === "RECEIVED" && method === "BANK_TRANSFER") {
        if (!selectedBankCard) {
          setServerError("کارت مقصد را انتخاب کنید.");
          return;
        }
        await createDepositSubmission({
          partyId: party.id,
          bankCardId: Number(selectedBankCard),
          amount: a,
          trackingCode,
          notes: depositNotes,
          receipt,
        });
        setNotice("واریزی ثبت شد و برای تأیید مالک در انتظار بررسی قرار گرفت.");
        setTrackingCode("");
        setDepositNotes("");
        setReceipt(null);
        listDepositSubmissions().then(setDeposits).catch(() => undefined);
      } else {
        await createPayment({
          direction,
          partyId: party.id,
          partyName: party.full_name,
          amount: a,
          method,
          idempotencyKey: keyRef.current,
        });
        const verb = direction === "RECEIVED" ? "دریافت " : "پرداخت ";
        const prep = direction === "RECEIVED" ? " از " : " به ";
        setNotice(verb + formatToman(a) + " تومان" + prep + party.full_name + " ثبت شد.");
      }

      setAmount("");
      keyRef.current = crypto.randomUUID();
      listTodayPayments().then(setPayments).catch(() => undefined);
    } catch (err) {
      setServerError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  async function deactivateCard(cardId: number) {
    setServerError("");
    setNotice("");
    try {
      await deactivateBankCard(cardId);
      setBankCards((old) => old.map((card) =>
        card.id === cardId ? { ...card, is_active: false, is_default: false } : card
      ));
      setNotice("کارت بانکی غیرفعال شد.");
    } catch (err) {
      setServerError(messageFor(err));
    }
  }

  async function reviewDeposit(id: number, action: "approve" | "reject", reason?: string) {
    setServerError("");
    setNotice("");
    try {
      await reviewDepositSubmission(id, action, reason);
      setDeposits(await listDepositSubmissions());
      if (action === "approve") setPayments(await listTodayPayments());
      setNotice(action === "approve" ? "واریزی تأیید شد و در حساب‌ها ثبت شد." : "واریزی رد شد.");
    } catch (err) {
      setServerError(messageFor(err));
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


      {method === "BANK_TRANSFER" && (
        <section className="bg-white rounded-2xl p-6 shadow-card flex flex-col gap-3">
          <h2 className="text-lg font-bold">اطلاعات واریز بانکی</h2>
          <Field label="کارت مقصد مالک">
            <select value={selectedBankCard} onChange={(e) => setSelectedBankCard(e.target.value)} className={inputClass}>
              <option value="">انتخاب کارت مقصد</option>
              {bankCards.filter((x) => x.is_active).map((card) => <option key={card.id} value={card.id}>{card.bank_name} ـ {card.masked_number} ـ {card.cardholder_name}</option>)}
            </select>
          </Field>
          <Field label="شماره پیگیری (اختیاری)"><input value={trackingCode} onChange={(e) => setTrackingCode(e.target.value)} className={inputClass}/></Field>
          <Field label="توضیحات (اختیاری)"><textarea value={depositNotes} onChange={(e) => setDepositNotes(e.target.value)} className={inputClass}/></Field>
          <Field label="تصویر فیش (اختیاری)"><input type="file" accept="image/*" onChange={(e) => setReceipt(e.target.files?.[0] ?? null)} className={inputClass}/></Field>
          <p className="text-xs text-muted">واریزی ابتدا در انتظار تأیید مالک می‌ماند و تا زمان تأیید وارد گزارش مالی نمی‌شود.</p>
        </section>
      )}

      <section className="bg-white rounded-2xl p-6 shadow-card flex flex-col gap-4">
        <h2 className="text-lg font-bold">کارت‌های بانکی فروشگاه</h2>
        {userRole === "OWNER" ? (
          <form onSubmit={async (e) => { e.preventDefault(); try { const card = await createBankCard({ bank_name: bankName, cardholder_name: cardholderName, card_number: cardNumber, is_default: defaultCard }); setBankCards((old) => [...old, card]); setSelectedBankCard(String(card.id)); setBankName(""); setCardholderName(""); setCardNumber(""); setDefaultCard(false); } catch (err) { setServerError(messageFor(err)); } }} className="grid grid-cols-[repeat(auto-fit,minmax(180px,1fr))] gap-3 items-end">
            <Field label="نام بانک"><input required value={bankName} onChange={(e) => setBankName(e.target.value)} className={inputClass}/></Field>
            <Field label="صاحب کارت"><input required value={cardholderName} onChange={(e) => setCardholderName(e.target.value)} className={inputClass}/></Field>
            <Field label="شماره کارت"><input required inputMode="numeric" maxLength={19} value={cardNumber} onChange={(e) => setCardNumber(e.target.value)} className={inputClass}/></Field>
            <label className="flex gap-2 text-sm pb-3"><input type="checkbox" checked={defaultCard} onChange={(e) => setDefaultCard(e.target.checked)}/> کارت پیش‌فرض</label>
            <button className={btnPrimary} type="submit">افزودن کارت</button>
          </form>
        ) : null}
        {bankCards.map((card) => <div key={card.id} className="flex items-center justify-between border-b border-sand py-2 text-sm"><span>{card.bank_name} ـ {card.masked_number} ـ {card.cardholder_name}{card.is_default ? " (پیش‌فرض)" : ""}</span>{userRole === "OWNER" && card.is_active && <button className="text-red-700" onClick={() => void deactivateCard(card.id)}>غیرفعال‌سازی</button>}</div>)}
        {bankCards.length === 0 && <p className="text-sm text-muted">هنوز کارتی ثبت نشده است.</p>}
      </section>

      <section className="bg-white rounded-2xl p-6 shadow-card flex flex-col gap-3">
        <h2 className="text-lg font-bold">واریزی‌های ثبت‌شده</h2>
        {deposits.map((d) => <div key={d.id} className="border-b border-sand py-3 flex flex-wrap items-center justify-between gap-3 text-sm">
          <div><strong>{d.party_name}</strong> ـ {formatToman(d.amount)} تومان<br/><span className="text-muted">{d.bank_name} {d.masked_card_number} · {d.submitted_by_name}</span><br/><span>{d.status === "PENDING" ? "در انتظار تأیید مالک" : d.status === "APPROVED" ? "تأیید شده" : "رد شده"}</span>{d.rejection_reason && <p className="text-red-700">{d.rejection_reason}</p>}{d.receipt_image_url && <a className="text-forest underline" href={d.receipt_image_url} target="_blank" rel="noreferrer">مشاهده فیش</a>}</div>
          {userRole === "OWNER" && d.status === "PENDING" && <div className="flex gap-2"><button className={btnPrimary} onClick={() => void reviewDeposit(d.id, "approve")}>تأیید</button><button className={btnSecondary} onClick={() => { const reason = window.prompt("علت رد واریزی را وارد کنید:"); if (reason?.trim()) void reviewDeposit(d.id, "reject", reason); }}>رد</button></div>}
        </div>)}
        {deposits.length === 0 && <p className="text-sm text-muted">واریزی ثبت‌شده‌ای وجود ندارد.</p>}
      </section>

      <Card compact className="flex flex-col gap-3 overflow-x-auto">
        <h2 className="text-lg font-bold">سوابق امروز</h2>

        {loading && <p className="text-sm text-muted">در حال بارگذاری...</p>}

        {!loading && payments.length === 0 && (
          <p className="text-sm text-muted py-6 text-center">
            امروز هنوز دریافت یا پرداختی ثبت نشده است.
          </p>
        )}

        {payments.length > 0 && (
          <table className="w-full min-w-[680px] border-collapse text-sm">
            <thead>
              <tr className="bg-ivory text-muted text-[13px] text-right">
                <th className="px-3 py-2.5 font-medium">شماره</th>
                <th className="px-3 py-2.5 font-medium">نوع</th>
                <th className="px-3 py-2.5 font-medium">شخص</th>
                <th className="px-3 py-2.5 font-medium">مبلغ (تومان)</th>
                <th className="px-3 py-2.5 font-medium">روش</th>
                <th className="px-3 py-2.5 font-medium">کارت مقصد</th>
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
                  <td className="px-3 py-3.5">{p.bank_card_bank_name ? `${p.bank_card_bank_name} ${p.bank_card_masked_number ?? ""}` : "—"}</td>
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