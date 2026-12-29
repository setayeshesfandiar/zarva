import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { register } from "../api/auth";
import { ApiException } from "../api/client";
import { messageFor } from "../api/errors";
import { Field, inputClass } from "../components/ui";
import { normalizeNumber } from "../utils/format";

const FIELDS = [
  { name: "full_name", label: "نام و نام خانوادگی", type: "text", auto: "name" },
  { name: "shop_name", label: "نام طلافروشی", type: "text", auto: "organization" },
  { name: "phone", label: "شماره تماس", type: "tel", auto: "tel" },
  { name: "address", label: "آدرس", type: "text", auto: "street-address" },
  { name: "username", label: "نام کاربری", type: "text", auto: "username" },
  { name: "password", label: "رمز عبور", type: "password", auto: "new-password" },
  { name: "password_confirm", label: "تکرار رمز عبور", type: "password", auto: "new-password" },
];

const REQUIRED = ["full_name", "shop_name", "username", "password", "password_confirm"];

// خطاهای اعتبارسنجی بک‌اند را به پیام هر فیلد تبدیل می‌کند
function backendErrors(err: unknown): { fields: Record<string, string>; general: string } {
  const fields: Record<string, string> = {};
  let general = "";

  if (!(err instanceof ApiException)) {
    return { fields, general: messageFor(err) };
  }

  const details = err.error.details;
  const names = FIELDS.map((f) => f.name);
  for (const key of Object.keys(details)) {
    const v = details[key];
    let text = "";
    if (Array.isArray(v) && v.length > 0) text = String(v[0]);
    else if (typeof v === "string") text = v;
    if (text === "") continue;
    if (names.includes(key)) fields[key] = text;
    else general = text;
  }

  if (Object.keys(fields).length === 0 && general === "") {
    if (err.status >= 500) general = messageFor(err);
    else general = err.error.message !== "" ? err.error.message : messageFor(err);
  }
  return { fields, general };
}

export default function RegisterPage() {
  const [form, setForm] = useState<Record<string, string>>({
    username: "",
    password: "",
    password_confirm: "",
    full_name: "",
    shop_name: "",
    phone: "",
    address: "",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [general, setGeneral] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  function set(name: string, value: string) {
    setForm({ ...form, [name]: value });
  }

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    for (const name of REQUIRED) {
      if (form[name].trim() === "") e[name] = "این فیلد الزامی است";
    }
    if (e.password_confirm === undefined && form.password !== form.password_confirm) {
      e.password_confirm = "رمز عبور و تکرار آن یکی نیست";
    }
    return e;
  }

  async function handleSubmit(ev: FormEvent) {
    ev.preventDefault();
    setGeneral("");
    const local = validate();
    setErrors(local);
    if (Object.keys(local).length > 0) return;

    setLoading(true);
    try {
      await register({
        username: form.username.trim(),
        password: form.password,
        password_confirm: form.password_confirm,
        full_name: form.full_name.trim(),
        shop_name: form.shop_name.trim(),
        phone: normalizeNumber(form.phone),
        address: form.address.trim(),
      });
      setSubmitted(true);
    } catch (err) {
      const be = backendErrors(err);
      setErrors(be.fields);
      setGeneral(be.general);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen bg-ivory text-espresso">
      <section className="hidden md:flex flex-1 min-w-0 bg-forest text-ivory p-16 flex-col justify-between">
        <div className="flex items-baseline gap-2.5">
            <span className="text-4xl font-bold">زروا</span>
          <span className="text-xs tracking-[3px] text-sand">ZARVA</span>
        </div>
        <div>
          <div className="w-12 h-[3px] bg-gold mb-5" />
          <div className="text-[32px] font-bold leading-normal">دقت در هر معامله</div>
          <p className="mt-3 text-[15px] leading-[1.9] text-sand max-w-[420px]">
            حساب مالک را بسازید و مغازه‌ی خود را در چند دقیقه راه‌اندازی کنید.
          </p>
        </div>
        <div className="text-xs text-sand">نسخه ۱٫۰</div>
      </section>

      <section className="flex-1 min-w-0 flex items-center justify-center px-6 py-12">
        <form
          onSubmit={handleSubmit}
          noValidate
          className="w-full max-w-[520px] bg-white rounded-2xl p-9 shadow-card flex flex-col gap-[18px]"
        >
          {submitted ? (
            <div className="flex flex-col gap-4">
              <h1 className="text-2xl font-bold">درخواست ثبت‌نام ثبت شد</h1>
              <p className="text-sm leading-7 text-muted">
                درخواست شما با موفقیت ثبت شد. حساب فروشگاه پس از بررسی و تأیید خرید توسط مدیر اصلی زروا فعال می‌شود.
                تا پیش از فعال‌سازی مجوز امکان ورود به برنامه وجود ندارد.
              </p>
              <p className="text-sm">
                نام کاربری: <b dir="ltr">{form.username.trim()}</b>
              </p>
              <Link to="/login" className="h-12 flex items-center justify-center rounded-xl bg-forest text-ivory text-[15px] font-medium">
                بازگشت به صفحه ورود
              </Link>
            </div>
          ) : (
            <>
          <div>
            <h1 className="text-2xl font-bold">ثبت‌نام مالک</h1>
            <div className="mt-1.5 text-sm text-muted">
              اطلاعات مالک و طلافروشی را وارد کنید.
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {FIELDS.map((f) => (
              <Field key={f.name} label={f.label} error={errors[f.name]}>
                <input
                  type={f.type}
                  autoComplete={f.auto}
                  value={form[f.name]}
                  onChange={(e) => set(f.name, e.target.value)}
                  className={inputClass}
                />
              </Field>
            ))}
          </div>

          {general && (
            <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">{general}</div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="h-12 rounded-xl bg-forest text-ivory text-[15px] font-medium disabled:opacity-50"
          >
            {loading ? "در حال ثبت‌نام..." : "ثبت‌نام و ورود"}
          </button>

          <div className="text-center text-[13px] text-muted">
            قبلاً ثبت‌نام کرده‌اید؟{" "}
            <Link to="/login" className="text-forest font-medium">
              وارد شوید
            </Link>
          </div>
            </>
          )}
        </form>
      </section>
    </div>
  );
}