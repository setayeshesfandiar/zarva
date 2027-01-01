import Decimal from "decimal.js";
import { USE_MOCK_ACCOUNT as USE_MOCK } from "./config";
import { getParty, type Party } from "./parties";
import { listInvoices } from "./invoices";
import { listStoredPaymentsForParty } from "./payments";
import { api } from "./client"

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

interface LedgerEntryApi {
  id: number;
  payment: number | null;
  reversal_of: number | null;
  entry_type: string;
  direction: "RECEIVED" | "PAID" | null;
  amount_money: string | null;
  gold_weight_grams: string | null;
  created_at: string;
}

interface StatementApi {
  money: { balance: string };
  gold: { by_purity: { purity: number; balance_grams: string }[] };
  entries: LedgerEntryApi[];
  pagination?: { page: number; page_size: number; total_items: number; total_pages: number };
}

export async function getAccount(partyId: number): Promise<Account> {
  if (!USE_MOCK) {
    const [party, firstStatement, invoices] = await Promise.all([
      getParty(partyId),
      api<StatementApi>("/parties/" + partyId + "/statement/?page=1&page_size=100"),
      listInvoices(),
    ]);
    const totalPages = firstStatement.pagination?.total_pages ?? 1;
    const laterStatements = await Promise.all(
      Array.from({ length: Math.max(0, totalPages - 1) }, (_, index) =>
        api<StatementApi>(
          "/parties/" + partyId + "/statement/?page=" + (index + 2) + "&page_size=100"
        )
      )
    );
    const statement: StatementApi = {
      ...firstStatement,
      entries: [
        ...firstStatement.entries,
        ...laterStatements.flatMap((page) => page.entries),
      ],
    };

    let goldTotal = new Decimal(0);
    for (const g of statement.gold.by_purity) {
      goldTotal = goldTotal.plus(g.balance_grams);
    }

    const rows: AccountEntry[] = [];

    for (const inv of invoices) {
      if (inv.party_id !== party.id) continue;
      const total = new Decimal(inv.grand_total_toman);
      const received = new Decimal(inv.received_toman);
      let settlement: Settlement = "NONE";
      if (total.minus(received).lte(0)) settlement = "FULL";
      else if (received.gt(0)) settlement = "PARTIAL";
      rows.push({
        id: "inv-" + inv.id,
        number: inv.invoice_number,
        kind: inv.kind,
        money: inv.grand_total_toman,
        gold: "",
        settlement: settlement,
        at: inv.created_at,
      });
    }

    for (const en of statement.entries) {
      if (en.entry_type !== "PAYMENT" || en.reversal_of !== null) continue;
      rows.push({
        id: "pay-" + en.id,
        number: "P-" + en.payment,
        kind: en.direction === "RECEIVED" ? "RECEIVE" : "PAY",
        money: en.amount_money ?? "0",
        gold: en.gold_weight_grams ?? "",
        at: en.created_at,
      });
    }

    rows.sort((a, b) => (b.at ?? "").localeCompare(a.at ?? ""));

    return {
      party: party,
      money_balance: statement.money.balance,
      gold_balance_grams: goldTotal.toString(),
      entries: rows,
    };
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