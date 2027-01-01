import { useCallback, useEffect, useState } from "react";
import { Badge, Card, PageHeader, btnPrimary } from "../components/ui";
import { messageFor } from "../api/errors";
import { createStaff, listStaff, setStaffActive, type StaffMember } from "../api/staff";

const EMPTY = { username: "", full_name: "", password: "", password_confirm: "" };

export default function StaffPage() {
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [form, setForm] = useState(EMPTY);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    try { setStaff(await listStaff()); setError(""); }
    catch (e) { setError(messageFor(e)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    let cancelled = false;
    listStaff()
      .then(data => {
        if (!cancelled) { setStaff(data); setError(""); }
      })
      .catch(e => {
        if (!cancelled) setError(messageFor(e));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      await createStaff(form);
      setForm(EMPTY);
      setNotice("حساب کارمند با موفقیت ایجاد شد.");
      await refresh();
    } catch (e) { setError(messageFor(e)); }
    finally { setSaving(false); }
  }

  async function toggle(member: StaffMember) {
    setError(""); setNotice("");
    try {
      await setStaffActive(member.id, !member.is_active);
      setNotice(member.is_active ? "حساب کارمند غیرفعال شد." : "حساب کارمند فعال شد.");
      await refresh();
    } catch (e) { setError(messageFor(e)); }
  }

  return <div className="flex flex-col gap-6">
    <PageHeader title="مدیریت کارکنان" subtitle="ایجاد حساب جداگانه و کنترل دسترسی کارکنان فروشگاه" />
    {error && <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">{error}</div>}
    {notice && <div className="rounded-xl bg-green-50 text-green-800 p-4 text-sm">{notice}</div>}
    <Card compact className="flex flex-col gap-4">
      <h2 className="text-lg font-bold">ایجاد حساب کارمند</h2>
      <form onSubmit={submit} className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <label className="flex flex-col gap-1 text-sm">نام و نام خانوادگی
          <input className="rounded-xl border border-sand px-3 py-2.5 bg-white" required value={form.full_name} onChange={e => setForm({...form, full_name:e.target.value})} />
        </label>
        <label className="flex flex-col gap-1 text-sm">نام کاربری یکتا
          <input className="rounded-xl border border-sand px-3 py-2.5 bg-white" required autoComplete="off" value={form.username} onChange={e => setForm({...form, username:e.target.value})} />
        </label>
        <label className="flex flex-col gap-1 text-sm">رمز عبور
          <input className="rounded-xl border border-sand px-3 py-2.5 bg-white" required type="password" autoComplete="new-password" value={form.password} onChange={e => setForm({...form, password:e.target.value})} />
        </label>
        <label className="flex flex-col gap-1 text-sm">تکرار رمز عبور
          <input className="rounded-xl border border-sand px-3 py-2.5 bg-white" required type="password" autoComplete="new-password" value={form.password_confirm} onChange={e => setForm({...form, password_confirm:e.target.value})} />
        </label>
        <div className="md:col-span-2"><button className={btnPrimary} disabled={saving}>{saving ? "در حال ثبت..." : "ایجاد حساب کارمند"}</button></div>
      </form>
    </Card>
    <Card compact className="flex flex-col gap-3 overflow-x-auto">
      <h2 className="text-lg font-bold">فهرست کارکنان</h2>
      {loading ? <p className="py-5 text-sm text-muted">در حال بارگذاری...</p> : staff.length === 0 ? <p className="py-5 text-sm text-muted text-center">هنوز حساب کارمندی ایجاد نشده است.</p> :
      <table className="w-full min-w-[520px] text-sm">
        <thead><tr className="bg-ivory text-muted text-right"><th className="px-3 py-2.5 font-medium">نام</th><th className="px-3 py-2.5 font-medium">نام کاربری</th><th className="px-3 py-2.5 font-medium">وضعیت</th><th className="px-3 py-2.5 font-medium">عملیات</th></tr></thead>
        <tbody>{staff.map(member => <tr key={member.id} className="border-b border-sand last:border-0">
          <td className="px-3 py-3">{member.full_name}</td><td className="px-3 py-3" dir="ltr">{member.username}</td>
          <td className="px-3 py-3">{member.is_active ? <Badge tone="success">فعال</Badge> : <Badge tone="warning">غیرفعال</Badge>}</td>
          <td className="px-3 py-3"><button className="text-sm text-forest underline" onClick={() => void toggle(member)}>{member.is_active ? "غیرفعال‌کردن" : "فعال‌کردن"}</button></td>
        </tr>)}</tbody>
      </table>}
    </Card>
  </div>;
}
