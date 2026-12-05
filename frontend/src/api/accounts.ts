import Decimal from "decimal.js";
import { USE_MOCK } from "./config";
import { getParty, type Party } from "./parties";
import { listInvoices } from "./invoices";
import { listStoredPaymentsForParty } from "./payments";

export type EntryKind =
  | "SALE"
  | "PURCHASE"
  | "RECEIVE"
  | "PAY"
  | "RETURN"
  | "CORRECTION";

export type Settlement = "FULL" | "PARTIAL" | "NONE";

export interface AccountEntry {
  id: string;
  number: string;
  kind: EntryKind;
  money: string;
  gold: string; // گرم. رشته‌ی خالی یعنی ندارد
  settlement?: Settlement; // فقط برای فروش و خرید
  at?: string; // زمان ثبت (برای مرتب‌سازی)
}

export interface Account {
  party: Party;
  money_balance: string; // مثبت: طرف حساب بدهکار است | منفی: مغازه بدهکار است
  gold_balance_grams: string;
  entries: AccountEntry[];
}

// ردیف‌های نمونه‌ی Figma برای «علی احمدی»
const SEED: Record<number, { balance: string; entries: AccountEntry[] }> = {
  1: {
    balance: "8087500",
    entries: [
      { id: "s1", number: "SAL-001024", kind: "SALE", money: "18500000", gold: "", settlement: "FULL" },
      { id: "s2", number: "SAL-001022", kind: "SALE", money: "28087500", gold: "", settlement: "PARTIAL" },
      { id: "s3", number: "REC-001018", kind: "RECEIVE", money: "10000000", gold: "" },
      { id: "s4", number: "RET-001011", kind: "RETURN", money: "4500000", gold: "1.2" },
    ],
  },
};

export async function getAccount(partyId: number): Promise<Account> {
  if (!USE_MOCK) {
    // قالب پاسخ /parties/{id}/balance/ و /ledger/ هنوز نهایی نیست
    // (Contract و Examples فرق دارند؛ مانده‌ی طلا هم باید به تفکیک عیار باشد)
    throw new Error("ACCOUNT_NOT_READY");
  }

  const party = await getParty(partyId);
  const seed = SEED[partyId];
  let balance = new Decimal(seed ? seed.balance : "0");

  const fresh: AccountEntry[] = [];

  const invoices = await listInvoices();
  for (const inv of invoices) {
    if (inv.party_name !== party.full_name) continue;

    const total = new Decimal(inv.grand_total_toman);
    const received = new Decimal(inv.received_toman);
    const rest = total.minus(received);

    let settlement: Settlement = "NONE";
    if (rest.lte(0)) settlement = "FULL";
    else if (received.gt(0)) settlement = "PARTIAL";

    // اصلاحیه در مانده لحاظ نمی‌شود تا قانونش مشخص شود (BD-10)
    if (inv.kind === "SALE") balance = balance.plus(rest);
    if (inv.kind === "PURCHASE") balance = balance.minus(rest);
    if (inv.kind === "RETURN") balance = balance.minus(total);

    fresh.push({
      id: "inv-" + inv.id,
      number: inv.invoice_number,
      kind: inv.kind,
      money: inv.grand_total_toman,
      gold: "",
      settlement: settlement,
      at: inv.created_at,
    });
  }

  for (const p of listStoredPaymentsForParty(partyId)) {
    const amount = new Decimal(p.amount_toman);
    if (p.direction === "RECEIVED") balance = balance.minus(amount);
    else balance = balance.plus(amount);

    fresh.push({
      id: "pay-" + p.id,
      number: p.number,
      kind: p.direction === "RECEIVED" ? "RECEIVE" : "PAY",
      money: p.amount_toman,
      gold: "",
      at: p.created_at,
    });
  }

  fresh.sort((a, b) => (b.at ?? "").localeCompare(a.at ?? ""));

  return {
    party: party,
    money_balance: balance.toDecimalPlaces(0).toString(),
    gold_balance_grams: "0",
    entries: [...fresh, ...(seed ? seed.entries : [])],
  };
}