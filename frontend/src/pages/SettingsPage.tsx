import { useEffect, useState, type FormEvent } from "react";
import { getSettings, saveSettings, type ShopSettings } from "../api/settings";
import { messageFor } from "../api/errors";
import { Field, PageHeader, btnPrimary, btnSecondary, inputClass } from "../components/ui";
import { isPercent, isValidCarat, normalizeNumber } from "../utils/format";

const lockedClass =
  "w-full h-11 px-3.5 rounded-xl border border-sand bg-ivory text-sm text-muted outline-none";

export default function SettingsPage() {
  const [saved, setSaved] = useState<ShopSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [shopName, setShopName] = useState("");
  const [phone, setPhone] = useState("");
  const [owner, setOwner] = useState("");
  const [address, setAddress] = useState("");
  const [carat, setCarat] = useState("");
  const [wage, setWage] = useState("");

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  function fill(s: ShopSettings) {
    setShopName(s.shop_name);
    setPhone(s.phone);
    setOwner(s.owner_name);
    setAddress(s.address);
    setCarat(String(s.default_carat));
    setWage(s.default_wage_percent);
  }

  useEffect(() => {
    getSettings()
      .then((s) => {
        setSaved(s);
        fill(s);
      })
      .catch((e) => setLoadError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    if (shopName.trim() === "") e.shopName = "نام طلافروشی را وارد کنید";
    const p = normalizeNumber(phone);
    if (p !== "" && !/^[0-9]{8,11}$/.test(p)) e.phone = "شماره تماس معتبر نیست";
    if (!isValidCarat(normalizeNumber(carat))) e.carat = "عیار معتبر نیست";
    if (!isPercent(normalizeNumber(wage))) e.wage = "درصد اجرت نامعتبر است";
    return e;
  }

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault();
    setNotice("");
    setServerError("");
    const errs = validate();
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;

    const next: ShopSettings = {
      shop_name: shopName.trim(),
      phone: normalizeNumber(phone),
      owner_name: owner.trim(),
      address: address.trim(),
      default_carat: Number(normalizeNumber(carat)),
      default_wage_percent: normalizeNumber(wage),
    };

    setSaving(true);
    try {
      await saveSettings(next);
      setSaved(next);
      fill(next);
      setNotice("تغییرات ذخیره شد.");
    } catch (err) {
      setServerError(messageFor(err));
    } finally {
      setSaving(false);
    }
  }

  function handleCancel() {
    if (saved) fill(saved);
    setErrors({});
    setNotice("");
    setServerError("");
  }

  if (loading) return <p className="p-8">در حال بارگذاری...</p>;

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-6">
      <PageHeader title="تنظیمات" subtitle="اطلاعات مغازه و پیش‌فرض‌ها" />

      {loadError && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-4 text-sm">
          {loadError}
        </div>
      )}

      <section className="bg-white rounded-2xl p-6 shadow-card flex flex-col gap-4">
        <h2 className="text-lg font-bold">اطلاعات مغازه</h2>
        <div className="flex flex-wrap gap-4">
          <Field label="نام طلافروشی" error={errors.shopName} className="min-w-[200px]">
            <input
              value={shopName}
              onChange={(e) => setShopName(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="شماره تماس" error={errors.phone} className="min-w-[200px]">
            <input
              inputMode="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className={inputClass}
            />
          </Field>
        </div>
        <div className="flex flex-wrap gap-4">
          <Field label="نام مالک" className="min-w-[200px]">
            <input
              value={owner}
              onChange={(e) => setOwner(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="آدرس" className="min-w-[200px]">
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className={inputClass}
            />
          </Field>
        </div>
      </section>

      <section className="bg-white rounded-2xl p-6 shadow-card flex flex-col gap-4">
        <h2 className="text-lg font-bold">پیش‌فرض‌های معامله</h2>
        <div className="flex flex-wrap gap-4">
          <Field label="واحد پول" className="min-w-[200px]">
            <input readOnly value="تومان" className={lockedClass} />
          </Field>
          <Field label="عیار پیش‌فرض" error={errors.carat} className="min-w-[200px]">
            <input
              inputMode="numeric"
              value={carat}
              onChange={(e) => setCarat(e.target.value)}
              className={inputClass}
            />
          </Field>
        </div>
        <div className="flex flex-wrap gap-4">
          <Field label="اجرت پیش‌فرض (درصد)" error={errors.wage} className="min-w-[200px]">
            <input
              inputMode="decimal"
              value={wage}
              onChange={(e) => setWage(e.target.value)}
              className={inputClass}
            />
          </Field>
          <Field label="فرمت تاریخ" className="min-w-[200px]">
            <input readOnly value="شمسی" className={lockedClass} />
          </Field>
        </div>
        <div className="text-xs text-muted">
          واحد پول و فرمت تاریخ در این نسخه ثابت‌اند. عیار و اجرت پیش‌فرض در فرم‌های
          فروش و خرید پر می‌شوند و در هر معامله قابل تغییرند.
        </div>
      </section>

      {notice && (
        <div className="rounded-xl bg-[#DCE8DF] text-[#1F3A2C] p-3 text-sm">{notice}</div>
      )}
      {serverError && (
        <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">{serverError}</div>
      )}

      <div className="flex gap-3">
        <button type="submit" disabled={saving || !saved} className={btnPrimary}>
          {saving ? "در حال ذخیره..." : "ذخیره تغییرات"}
        </button>
        <button type="button" onClick={handleCancel} className={btnSecondary}>
          انصراف
        </button>
      </div>
    </form>
  );
}