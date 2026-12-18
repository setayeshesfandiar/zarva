import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import Decimal from "decimal.js";
import { ApiException } from "../api/client";
import {
  getAccount,
  type Account,
  type AccountEntry,
  type EntryKind,
} from "../api/accounts";
import { messageFor } from "../api/errors";
import { Badge, Card, PageHeader, btnPrimary, btnSecondary } from "../components/ui";
import { formatToman, toPersianDigits } from "../utils/format";

const KIND_LABEL: Record<EntryKind, string> = {
  SALE: "فروش",
  PURCHASE: "خرید",
  RECEIVE: "دریافت",
  PAY: "پرداخت",
  RETURN: "مرجوعی",
  CORRECTION: "اصلاحیه",
};

function EntryBadge({ entry }: { entry: AccountEntry }) {
  if (entry.kind === "SALE" || entry.kind === "PURCHASE") {
    if (entry.settlement === "FULL") return <Badge tone="success">تسویه‌شده</Badge>;
    if (entry.settlement === "PARTIAL") return <Badge tone="warning">تسویه ناقص</Badge>;
    return <Badge>تسویه نشده</Badge>;
  }
  if (entry.kind === "RECEIVE" || entry.kind === "PAY") return <Badge>پرداخت</Badge>;
  return <Badge>اصلاحی</Badge>;
}

export default function AccountPage() {
  const { id } = useParams();
  const [account, setAccount] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getAccount(Number(id))
      .then(setAccount)
      .catch((e) => {
        if (e instanceof ApiException && e.status === 404) {
          setError("شخص موردنظر پیدا نشد.");
        } else {
          setError(messageFor(e));
        }
      })
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="p-8">در حال بارگذاری...</p>;

  if (!account) {
    return (
      <div className="flex flex-col gap-4">
        <PageHeader title="حساب" />
        <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">
          {error === "" ? "خطایی رخ داد." : error}
        </div>
        <Link to="/parties" className={btnSecondary + " w-fit"}>
          بازگشت به اشخاص
        </Link>
      </div>
    );
  }

  const party = account.party;
  const roles = party.roles;
  const supplierOnly =
    roles !== undefined && roles.includes("SUPPLIER") && !roles.includes("CUSTOMER");
  const who = supplierOnly ? "فروشنده" : "مشتری";

  const money = new Decimal(account.money_balance);
  let moneyLabel = "مانده ریالی";
  let moneyNote = "وضعیت: تسویه";
  if (money.gt(0)) {
    moneyLabel = "مانده ریالی · بدهکار";
    moneyNote = "وضعیت: " + who + " بدهکار است";
  }
  if (money.lt(0)) {
    moneyLabel = "مانده ریالی · بستانکار";
    moneyNote = "وضعیت: مغازه بدهکار است";
  }

  const gold = new Decimal(account.gold_balance_grams);
  let goldNote = "وضعیت: تسویه";
  if (gold.gt(0)) goldNote = "وضعیت: " + who + " بدهکار طلا است";
  if (gold.lt(0)) goldNote = "وضعیت: مغازه بدهکار طلا است";

  const subtitle = party.phone
    ? party.full_name + " · موبایل " + toPersianDigits(party.phone)
    : party.full_name;

  return (
    <div className="flex flex-col gap-6">
      <Link to="/parties" className="text-sm text-muted w-fit -mb-3">
        → بازگشت به اشخاص
      </Link>

      <PageHeader
        title={supplierOnly ? "حساب فروشنده" : "حساب مشتری"}
        subtitle={subtitle}
        actions={
          <>
            <Link to={"/payments?party=" + party.id} className={btnSecondary}>
              ثبت دریافت
            </Link>
            <Link to={"/payments?party=" + party.id} className={btnPrimary}>
              ثبت پرداخت
            </Link>
          </>
        }
      />

      <section className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4">
        <div className="bg-forest text-ivory rounded-2xl p-5 shadow-card">
          <div className="text-[13px] text-sand">{moneyLabel}</div>
          <div className="mt-2 text-[22px] font-bold">
            {formatToman(money.abs().toString())} تومان
          </div>
          <div className="mt-1 text-[13px] text-sand">{moneyNote}</div>
        </div>
        <div className="bg-forest text-ivory rounded-2xl p-5 shadow-card">
          <div className="text-[13px] text-sand">مانده طلایی</div>
          <div className="mt-2 text-[22px] font-bold">
            {Number(gold.abs().toString()).toLocaleString("fa-IR")} گرم
          </div>
          <div className="mt-1 text-[13px] text-sand">{goldNote}</div>
        </div>

        <div className="bg-white text-espresso rounded-2xl p-5 shadow-card">
          <div className="text-[13px] text-muted">تعداد معاملات</div>
          <div className="mt-2 text-[22px] font-bold">
            {account.entries.length.toLocaleString("fa-IR")}
          </div>
          <div className="mt-1 text-[13px] text-muted">از ابتدای ثبت</div>
        </div>
      </section>

      <Card compact className="flex flex-col gap-3 overflow-x-auto">
        <h2 className="text-lg font-bold">سابقه معاملات و پرداخت‌ها</h2>

        {account.entries.length === 0 ? (
          <p className="text-sm text-muted py-6 text-center">
            هنوز معامله‌ای برای این شخص ثبت نشده است.
          </p>
        ) : (
          <table className="w-full min-w-[560px] border-collapse text-sm">
            <thead>
              <tr className="bg-ivory text-muted text-[13px] text-right">
                <th className="px-3 py-2.5 font-medium">شماره</th>
                <th className="px-3 py-2.5 font-medium">نوع</th>
                <th className="px-3 py-2.5 font-medium">مبلغ ریالی (تومان)</th>
                <th className="px-3 py-2.5 font-medium">مقدار طلایی</th>
                <th className="px-3 py-2.5 font-medium">وضعیت</th>
              </tr>
            </thead>
            <tbody>
              {account.entries.map((en) => (
                <tr key={en.id} className="border-b border-sand last:border-0">
                  <td className="px-3 py-3.5 text-right" dir="ltr">
                    {en.number}
                  </td>
                  <td className="px-3 py-3.5">{KIND_LABEL[en.kind]}</td>
                  <td className="px-3 py-3.5">{formatToman(en.money)}</td>
                  <td className="px-3 py-3.5">
                    {en.gold === ""
                      ? "—"
                      : Number(en.gold).toLocaleString("fa-IR") + " گرم"}
                  </td>
                  <td className="px-3 py-3.5">
                    <EntryBadge entry={en} />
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