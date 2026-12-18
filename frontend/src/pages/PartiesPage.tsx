import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { createParty , listAllParties, type Party } from "../api/parties";
import { messageFor } from "../api/errors";
import { Card, PageHeader, inputClass } from "../components/ui";
import { normalizeNumber, toPersianDigits } from "../utils/format";

const ROLE_LABEL: Record<string, string> = {
  CUSTOMER: "مشتری",
  SUPPLIER: "فروشنده",
  OTHER: "سایر",
};

function matches(p: Party, q: string): boolean {
  if (q === "") return true;
  if (p.full_name.includes(q)) return true;
  const digits = normalizeNumber(q);
  if (p.phone && digits !== "" && p.phone.includes(digits)) return true;
  return false;
}

export default function PartiesPage() {
  const [parties, setParties] = useState<Party[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState("CUSTOMER");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  async function handleSave() {
    if (fullName.trim() === "") {
      setFormError("نام شخص را وارد کنید.");
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const created = await createParty({
        full_name: fullName.trim(),
        phone: normalizeNumber(phone),
        roles: [role],
      });
      setParties((prev) => [created, ...prev]);
      setFullName("");
      setPhone("");
      setRole("CUSTOMER");
      setShowForm(false);
    } catch (e) {
      setFormError(messageFor(e));
    } finally {
      setSaving(false);
    }
  }

  useEffect(() => {
    listAllParties()
      .then(setParties)
      .catch((e) => setError(messageFor(e)))
      .finally(() => setLoading(false));
  }, []);

  const shown = parties.filter((p) => matches(p, search.trim()));

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="اشخاص" subtitle="مشتریان و فروشندگان" />

      {error && (
        <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">{error}</div>
      )}

      <Card compact className="flex flex-col gap-4 overflow-x-auto">
        <div className="flex items-center justify-between gap-3">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="جست‌وجوی نام یا موبایل"
          className={inputClass + " max-w-xs"}
        />
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="rounded-xl bg-forest text-white px-4 py-2 text-sm font-medium"
        >
          {showForm ? "انصراف" : "افزودن شخص"}
        </button>
      </div>

      {showForm && (
        <div className="flex flex-col gap-3 rounded-xl bg-ivory p-4">
          <input
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="نام و نام خانوادگی"
            className={inputClass}
          />
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="موبایل (اختیاری)"
            className={inputClass}
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className={inputClass}
          >
            <option value="CUSTOMER">مشتری</option>
            <option value="SUPPLIER">فروشنده</option>
          </select>
          {formError && <p className="text-sm text-red-700">{formError}</p>}
          <button
            type="button"
            onClick={handleSave}
            disabled={saving}
            className="rounded-xl bg-forest text-white px-4 py-2 text-sm font-medium"
          >
            {saving ? "در حال ذخیره..." : "ذخیره"}
          </button>
        </div>
      )}

        {loading && <p className="text-sm text-muted">در حال بارگذاری...</p>}

        {!loading && shown.length === 0 && (
          <p className="text-sm text-muted py-6 text-center">شخصی یافت نشد.</p>
        )}

        {shown.length > 0 && (
          <table className="w-full min-w-[560px] border-collapse text-sm">
            <thead>
              <tr className="bg-ivory text-muted text-[13px] text-right">
                <th className="px-3 py-2.5 font-medium">نام</th>
                <th className="px-3 py-2.5 font-medium">نقش</th>
                <th className="px-3 py-2.5 font-medium">موبایل</th>
                <th className="px-3 py-2.5 font-medium">حساب</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.id} className="border-b border-sand last:border-0">
                  <td className="px-3 py-3.5">{p.full_name}</td>
                  <td className="px-3 py-3.5">
                    {p.roles
                      ? p.roles.map((r) => ROLE_LABEL[r] ?? r).join(" و ")
                      : "—"}
                  </td>
                  <td className="px-3 py-3.5">
                    {p.phone ? toPersianDigits(p.phone) : "—"}
                  </td>
                  <td className="px-3 py-3.5">
                    <Link to={"/parties/" + p.id} className="text-forest font-medium">
                      مشاهده حساب
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}