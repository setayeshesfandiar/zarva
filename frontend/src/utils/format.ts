const FA = "۰۱۲۳۴۵۶۷۸۹";
const AR = "٠١٢٣٤٥٦٧٨٩";
const SKIP = ["٬", ",", " "];
const DEC = /^(0|[1-9][0-9]*)(\.[0-9]+)?$/;

// ارقام فارسی و عربی را به انگلیسی تبدیل می‌کند و جداکننده‌ها را حذف می‌کند
export function normalizeNumber(input: string): string {
  let out = "";
  for (const ch of input) {
    if (SKIP.includes(ch)) continue;
    const f = FA.indexOf(ch);
    const a = AR.indexOf(ch);
    if (f >= 0) out += String(f);
    else if (a >= 0) out += String(a);
    else if (ch === "٫") out += ".";
    else out += ch;
  }
  return out;
}

// فقط عدد صحیح مثبت (بدون صفر ابتدایی)
export function isPositiveInteger(s: string): boolean {
  return /^[1-9][0-9]*$/.test(s);
}

export function decimalPlaces(s: string): number {
  const i = s.indexOf(".");
  return i < 0 ? 0 : s.length - i - 1;
}

export function isNonNegativeDecimal(s: string): boolean {
  return DEC.test(s);
}

// وزن: مثبت و حداکثر ۳ رقم اعشار
export function isValidWeight(s: string): boolean {
  return DEC.test(s) && Number(s) > 0 && decimalPlaces(s) <= 3;
}

// درصد: بین ۰ و ۱۰۰
export function isPercent(s: string): boolean {
  return DEC.test(s) && Number(s) <= 100;
}

// عیار: عدد صحیح ۱ تا ۲۴
export function isValidCarat(s: string): boolean {
  return /^[0-9]+$/.test(s) && Number(s) >= 1 && Number(s) <= 24;
}

// فقط برای نمایش. مقدار اصلی همیشه string می‌ماند
export function formatToman(value: string): string {
  return Number(value).toLocaleString("fa-IR");
}

// خروجی مثل ۳٫۵۰ (مطابق Figma)
export function formatWeight(w: string): string {
  return Number(w).toLocaleString("fa-IR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 3,
  });
}

// خروجی مثل ۱۴۰۵/۰۸/۲۳ (مطابق Figma)
export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat("fa-IR", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(iso));
}

// خروجی مثل ۰۹:۴۰
export function formatTime(iso: string): string {
  return new Intl.DateTimeFormat("fa-IR", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(new Date(iso));
}

// ارقام انگلیسی را فارسی می‌کند (برای نمایش شماره موبایل)
export function toPersianDigits(s: string): string {
  let out = "";
  for (const ch of s) {
    const i = "0123456789".indexOf(ch);
    out += i >= 0 ? FA[i] : ch;
  }
  return out;
}

// خروجی مثل: شنبه ۲۴ آذر ۱۴۰۵ (با ترتیب ثابت و محافظت در برابر برعکس شدن)
export function formatLongDate(d: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat("fa-IR", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).formatToParts(d);

  function get(type: string): string {
    const p = parts.find((x) => x.type === type);
    return p ? p.value : "";
  }

  const text =
    get("weekday") + " " + get("day") + " " + get("month") + " " + get("year");
  return "\u2067" + text + "\u2069";
}
