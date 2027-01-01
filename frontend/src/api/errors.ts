import { ApiException } from "./client";

const MESSAGES: Record<string, string> = {
  VALIDATION_ERROR: "اطلاعات واردشده معتبر نیست.",
  INSUFFICIENT_STOCK: "موجودی کافی نیست.",
  INVALID_PARTY: "مشتری معتبر نیست.",
  INVALID_PRODUCT: "کالا معتبر نیست.",
  PERMISSION_DENIED: "دسترسی ندارید.",
  CROSS_SHOP_ACCESS_DENIED: "دسترسی ندارید.",
  IDEMPOTENCY_CONFLICT: "این فاکتور قبلاً ثبت شده است.",
  DUPLICATE_REQUEST: "این فاکتور قبلاً ثبت شده است.",
  INVALID_INVOICE_STATUS: "وضعیت فاکتور اجازه‌ی این عملیات را نمی‌دهد.",
  NETWORK_ERROR: "اتصال به سرور برقرار نشد. دوباره تلاش کنید.",
  RATE_LIMITED: "تعداد درخواست‌ها بیش از حد مجاز است. کمی بعد دوباره تلاش کنید.",
  INTERNAL_ERROR: "خطای سرور. دوباره تلاش کنید.",
  TOKEN_EXPIRED: "نشست شما منقضی شده است. دوباره وارد شوید.",
  AUTHENTICATION_REQUIRED: "برای ادامه وارد شوید.",
  SHOP_MEMBERSHIP_REQUIRED: "حساب شما به هیچ طلافروشی فعالی وصل نیست. با مدیر سامانه تماس بگیرید.",
};

export function messageFor(err: unknown): string {
  if (err instanceof ApiException) {
    const m = MESSAGES[err.error.code];
    if (m) return m;
    if (err.status >= 500) return MESSAGES.INTERNAL_ERROR;
    if (err.status >= 400 && err.error.message) return err.error.message;
  }
  return "خطایی رخ داد. دوباره تلاش کنید.";
}
