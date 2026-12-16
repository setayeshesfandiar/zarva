import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { login } from "../api/auth";
import { ApiException } from "../api/client";
import { messageFor } from "../api/errors";
import { inputClass } from "../components/ui";

export default function LoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  let cannotSubmit = loading;
  if (username.trim() === "") cannotSubmit = true;
  if (password === "") cannotSubmit = true;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(username.trim(), password);
      navigate("/dashboard");
    } catch (err) {
      if (err instanceof ApiException && err.error.code === "INVALID_CREDENTIALS") {
        setError("نام کاربری یا رمز عبور اشتباه است.");
      } else {
        setError(messageFor(err));
      }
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
            مدیریت خرید و فروش، موجودی و حساب ریالی و طلایی اشخاص، در یک محیط یکپارچه.
          </p>
        </div>

        <div className="text-xs text-sand">نسخه ۱٫۰</div>
      </section>

      <section className="flex-1 min-w-0 flex items-center justify-center px-6 py-12">
        <form
          onSubmit={handleSubmit}
          noValidate
          className="w-full max-w-[400px] bg-white rounded-2xl p-9 shadow-card flex flex-col gap-[18px]"
        >
          <div>
            <h1 className="text-2xl font-bold">ورود به زروا</h1>
            <div className="mt-1.5 text-sm text-muted">
              برای ادامه وارد حساب خود شوید.
            </div>
          </div>

          <div>
            <label htmlFor="username" className="block text-[13px] mb-1.5">
              نام کاربری
            </label>
            <input
              id="username"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className={inputClass}
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-[13px] mb-1.5">
              رمز عبور
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputClass}
            />
          </div>

          <div className="flex items-center justify-between text-[13px]">
            <label
              className="flex items-center gap-2 text-muted"
              title="سیاست دستگاه مورد اعتماد هنوز نهایی نشده است"
            >
              <input type="checkbox" disabled />
              مرا به خاطر بسپار
            </label>
            <span className="text-forest font-medium">رمز را فراموش کرده‌ام</span>
          </div>

          {error && (
            <div className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">{error}</div>
          )}

          <button
            type="submit"
            disabled={cannotSubmit}
            className="h-12 rounded-xl bg-forest text-ivory text-[15px] font-medium disabled:opacity-50"
          >
            {loading ? "در حال ورود..." : "ورود"}
          </button>
          <div className="text-center text-[13px] text-muted">
            حساب کاربری ندارید؟{" "}
            <Link to="/register" className="text-forest font-medium">
              ثبت‌نام کنید
            </Link>
          </div>
        </form>
      </section>
    </div>
  );
}