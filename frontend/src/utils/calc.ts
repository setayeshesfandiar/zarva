import Decimal from "decimal.js";

export interface Preview {
  goldValue: string;
  wage: string;
  total: string;
}

function round(d: Decimal): string {
  return d.toDecimalPlaces(0, Decimal.ROUND_HALF_UP).toString();
}

// فقط پیش‌نمایش. مبلغ رسمی را بک‌اند حساب می‌کند.
// فرمول فعلی مطابق Figma: ارزش طلا + اجرت (سود و مالیات هنوز تأیید نشده)
export function calcPreview(weight: string, price: string, wagePercent: string): Preview {
  const base = new Decimal(weight).mul(price);
  const wage = base.mul(wagePercent).div(100);
  const total = base.plus(wage);
  return { goldValue: round(base), wage: round(wage), total: round(total) };
}

// خرید: ارزش طلا = وزن × قیمت خرید هر گرم (کسر و تبدیل عیار هنوز تأیید نشده)
export function calcPurchase(weight: string, price: string): string {
  return round(new Decimal(weight).mul(price));
}