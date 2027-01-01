import { api } from "./client";

export interface StaffMember {
  id: number;
  username: string;
  full_name: string;
  role?: string;
  is_active: boolean;
  date_joined?: string;
}

export interface CreateStaffInput {
  username: string;
  password: string;
  password_confirm: string;
  full_name: string;
}

export function listStaff() {
  return api<StaffMember[]>("/auth/staff/");
}

export function createStaff(input: CreateStaffInput) {
  return api<StaffMember>("/auth/staff/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function setStaffActive(id: number, is_active: boolean) {
  return api<StaffMember>("/auth/staff/" + id + "/", {
    method: "PATCH",
    body: JSON.stringify({ is_active }),
  });
}
