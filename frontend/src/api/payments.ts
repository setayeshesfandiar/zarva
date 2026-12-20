import { api } from "./client";
import { USE_MOCK_PAMENTS as USE_MOCK } from "./config";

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
  method?: Method;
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

interface PaymentApi {
  id: number;
  party: number;
  party_name: string;
  direction: Direction;
  method: "MONEY" | "GOLD";
  payment_method: Method | null;
  amount_money: string | null;
  created_at: string;
}

function fromApi(p: PaymentApi): Payment {
  return {
    id: p.id,
    number: "P-" + p.id,
    direction: p.direction,
    party_id: p.party,
    party_name: p.party_name,
    amount_toman: p.amount_money ?? "0",
    method: p.payment_method ?? undefined,
    created_at: p.created_at,
  };
}

export async function listTodayPayments(): Promise<Payment[]> {
  if (!USE_MOCK) {
    const list = await api<PaymentApi[]>("/payments/?page_size=100");
    return list
      .filter((p) => p.method === "MONEY")
      .map(fromApi)
      .filter((p) => isToday(p.created_at))
      .sort((a, b) => b.id - a.id);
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
      direction: input.direction,
      method: "MONEY",
      payment_method: input.method,
      amount_money: input.amount,
      idempotency_key: input.idempotencyKey,
    }),
  });
}