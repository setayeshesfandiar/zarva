import { Link } from "react-router-dom";
import { btnPrimary, btnSecondary } from "../components/ui";

const FEATURES = [
  {
    title: "خرید و فروش یکپارچه",
    text: "ثبت فاکتور با وزن، عیار، اجرت و قیمت روز، با محاسبه خودکار مبلغ.",
  },
  {
    title: "موجودی دقیق",
    text: "هر قطعه شناسه یکتا و وضعیت و تاریخچه‌ای قابل پیگیری دارد.",
  },
  {
    title: "حساب ریالی و طلایی",
    text: "مانده ریالی و طلایی هر شخص جدا از هم نگه‌داری می‌شود.",
  },
  {
    title: "اصلاحیه و مرجوعی",
    text: "فاکتور اصلی حفظ می‌شود و اصلاح‌ها با سند جداگانه ثبت می‌شوند.",
  },
  {
    title: "شناسنامه دیجیتال و QR",
    text: "برای هر قطعه QR اختصاصی بسازید، چاپ کنید و با اسکن ببینید.",
  },
  {
    title: "بستن روز",
    text: "خلاصه خرید، فروش، گردش و موجودی را بررسی و گزارش نهایی را ذخیره کنید.",
  },
];

export default function LandingPage() {
  // کاربری که قبلاً وارد شده، به‌جای صفحه‌ی ورود مستقیم به داشبورد می‌رود
  const target = localStorage.getItem("access") !== null ? "/dashboard" : "/login";

  return (
    <div className="min-h-screen bg-ivory text-espresso">
      <nav className="flex flex-wrap items-center justify-between gap-4 px-6 md:px-20 py-6">
        <div className="flex items-baseline gap-2">
          <span className="text-[28px] font-bold text-forest">زروا</span>
          <span className="text-[11px] tracking-[2px] text-muted">ZARVA</span>
        </div>
        <div className="flex flex-wrap items-center gap-7 text-sm">
          <a href="#features">ویژگی‌ها</a>
          <a href="#features">شناسنامه دیجیتال</a>
          <a href="#about">درباره زروا</a>
          <Link to={target} className={btnPrimary}>
            ورود
          </Link>
        </div>
      </nav>

      <section
        id="about"
        className="px-6 md:px-20 pt-12 md:pt-[72px] pb-16 md:pb-[88px] flex flex-col gap-5 max-w-[760px]"
      >
        <div className="w-14 h-[3px] bg-gold" />
        <h1 className="text-4xl md:text-[52px] leading-[1.4] font-bold text-forest">
          دقت در هر معامله
        </h1>
        <p className="text-lg leading-loose text-muted">
          نرم‌افزار مدیریت و حسابداری طلافروشی؛ خرید و فروش، موجودی، حساب ریالی و
          طلایی و بستن روز، در یک محیط یکپارچه.
        </p>
        <div className="flex flex-wrap gap-3 mt-2">
          <Link to={target} className={btnPrimary}>
            شروع کنید
          </Link>
          <a href="#features" className={btnSecondary}>
            مشاهده ویژگی‌ها
          </a>
        </div>
      </section>

      <section id="features" className="px-6 md:px-20 pb-20">
        <h2 className="mb-6 text-[28px] font-bold">هر آنچه برای مغازه لازم است</h2>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(300px,1fr))] gap-4">
          {FEATURES.map((f) => (
            <div key={f.title} className="bg-white rounded-2xl p-6 shadow-card">
              <div className="w-8 h-[3px] bg-gold mb-3.5" />
              <div className="text-base font-bold">{f.title}</div>
              <div className="mt-2 text-sm leading-[1.9] text-muted">{f.text}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-6 md:mx-20 mb-20 bg-forest text-ivory rounded-2xl p-8 md:p-12 flex flex-wrap items-center justify-between gap-6">
        <div>
          <div className="text-2xl font-bold">آماده شروع هستید؟</div>
          <div className="mt-2 text-sm text-sand">معاملات امروز را با دقت ثبت کنید.</div>
        </div>
        <Link
          to={target}
          className="h-12 px-8 rounded-xl bg-ivory text-forest text-[15px] font-medium flex items-center"
        >
          ورود به زروا
        </Link>
      </section>

      <footer className="px-6 md:px-20 py-6 border-t border-sand text-[13px] text-muted flex flex-wrap justify-between gap-2">
        <span>زروا؛ دقت در هر معامله.</span>
        <span>ZARVA · نسخه ۱٫۰</span>
      </footer>
    </div>
  );
}