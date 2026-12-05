import { api } from "./client";
import { USE_MOCK } from "./config";

export type Direction = "RECEIVED" | "PAID";
export type Method = "CASH" | "CARD" | "BANK_TRANSFER";

export const METHODS: { value: Method; label: string }[] = [
  { value: "CASH", label: "نقد" },
  { value: "CARD", label: "کارت" },
  { value: "BANK_TRANSFER", label: "حواله" },
];

export interface Payment {
  id: number;
  number: string;
  direction: Direction;
  party_id: number;
  party_name: string;
  amount_toman: string;
  method: Method;
  created_at: string;
}

export interface PaymentInput {
  direction: Direction;
  partyId: number;
  partyName: string;
  amount: string;
  method: Method;
  idempotencyKey: string;
}

const KEY = "mock_payments";

function readStored(): Payment[] {
  return JSON.parse(localStorage.getItem(KEY) ?? "[]");
}

function todayAt(h: number, m: number): string {
  const d = new Date();
  d.setHours(h, m, 0, 0);
  return d.toISOString();
}

function isToday(iso: string): boolean {
  return new Date(iso).toDateString() === new Date().toDateString();
}

// داده‌ی نمونه‌ی Figma (همیشه برای «امروز»)
function seed(): Payment[] {
  return [
    { id: 208, number: "P-208", direction: "RECEIVED", party_id: 0, party_name: "نام مشتری", amount_toman: "10000000", method: "CASH", created_at: todayAt(9, 40) },
    { id: 207, number: "P-207", direction: "PAID", party_id: 0, party_name: "نام فروشنده", amount_toman: "50000000", method: "BANK_TRANSFER", created_at: todayAt(11, 15) },
    { id: 206, number: "P-206", direction: "RECEIVED", party_id: 0, party_name: "نام مشتری", amount_toman: "20000000", method: "CARD", created_at: todayAt(13, 0) },
    { id: 205, number: "P-205", direction: "RECEIVED", party_id: 0, party_name: "نام مشتری", amount_toman: "60000000", method: "BANK_TRANSFER", created_at: todayAt(16, 20) },
  ];
}

export async function listTodayPayments(): Promise<Payment[]> {
  if (!USE_MOCK) {
    // پاسخ GET /payments/ در قرارداد نام شخص و ساعت ندارد و فیلتر تاریخ هم ندارد
    // بعد از نهایی شدن قالب فهرست، اینجا وصل می‌شود
    throw new Error("PAYMENT_LIST_NOT_READY");
  }
  return [...seed(), ...readStored()]
    .filter((p) => isToday(p.created_at))
    .sort((a, b) => b.id - a.id);
}

// برای ساخت حساب اشخاص (فقط Mock)
export function listStoredPaymentsForParty(partyId: number): Payment[] {
  return readStored().filter((p) => p.party_id === partyId);
}

export async function createPayment(input: PaymentInput): Promise<void> {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 400));
    const list = readStored();
    const id = 209 + list.length;
    list.push({
      id: id,
      number: "P-" + id,
      direction: input.direction,
      party_id: input.partyId,
      party_name: input.partyName,
      amount_toman: input.amount,
      method: input.method,
      created_at: new Date().toISOString(),
    });
    localStorage.setItem(KEY, JSON.stringify(list));
    return;
  }

  await api("/payments/", {
    method: "POST",
    headers: { "Idempotency-Key": input.idempotencyKey },
    body: JSON.stringify({
      party_id: input.partyId,
      payment_type: "MONEY",
      direction: input.direction,
      amount_toman: input.amount,
      payment_method: input.method,
      payment_date: new Date().toISOString().slice(0, 10),
    }),
  });
}