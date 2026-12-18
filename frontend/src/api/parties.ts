import { api, ApiException } from "./client";
import { USE_MOCK_PARTIES as USE_MOCK} from "./config";

export interface Party {
  id: number;
  full_name: string;
  phone?: string;
  roles?: string[];
}

const CUSTOMERS: Party[] = [
  { id: 1, full_name: "علی احمدی", phone: "09120000001", roles: ["CUSTOMER"] },
  { id: 2, full_name: "مریم رضایی", phone: "09120000002", roles: ["CUSTOMER"] },
  { id: 3, full_name: "حسین کریمی", phone: "09120000003", roles: ["CUSTOMER"] },
];

const SUPPLIERS: Party[] = [
  { id: 11, full_name: "احمد زرگر", phone: "09120000011", roles: ["SUPPLIER"] },
  { id: 12, full_name: "رضا طلایی", phone: "09120000012", roles: ["SUPPLIER"] },
  { id: 13, full_name: "کارگاه نیکو", phone: "09120000013", roles: ["SUPPLIER"] },
];

export async function listParties(): Promise<Party[]> {
  if (USE_MOCK) return CUSTOMERS;
  return api<Party[]>("/parties/?role=CUSTOMER&page_size=100");
}

export async function listSuppliers(): Promise<Party[]> {
  if (USE_MOCK) return SUPPLIERS;
  return api<Party[]>("/parties/?role=SUPPLIER&page_size=100");
}

export async function listAllParties(): Promise<Party[]> {
  if (USE_MOCK) return [...CUSTOMERS, ...SUPPLIERS];
  return api<Party[]>("/parties/?page_size=100");
}

export async function getParty(id: number): Promise<Party> {
  if (USE_MOCK) {
    const found = [...CUSTOMERS, ...SUPPLIERS].find((p) => p.id === id);
    if (!found) {
      throw new ApiException(404, {
        code: "RESOURCE_NOT_FOUND",
        message: "Not found",
        details: {},
      });
    }
    return found;
  }
  return api<Party>("/parties/" + id + "/");
}

export async function createParty(input: {
  full_name: string;
  phone?: string;
  roles: string[];
}): Promise<Party> {
  if (USE_MOCK) {
    return {
      id: Date.now(),
      full_name: input.full_name,
      phone: input.phone,
      roles: input.roles,
    };
  }
  return api<Party>("/parties/", {
    method: "POST",
    body: JSON.stringify({ ...input, phone: input.phone || undefined }),
  });
}