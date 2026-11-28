import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getMe, logout, type User } from "../api/auth";

export default function DashboardPage() {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => navigate("/login"));
  }, [navigate]);

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  if (!user) return <p className="p-8">در حال بارگذاری...</p>;

  return (
    <div>
      <header className="bg-white shadow p-4 flex items-center justify-between">
        <h1 className="text-xl font-bold text-amber-600">زروا</h1>
        <div className="flex items-center gap-4">
          <span>{user.full_name}</span>
          <button onClick={handleLogout} className="text-red-600">
            خروج
          </button>
        </div>
      </header>
      <main className="p-8">
        <h2 className="text-2xl font-bold">داشبورد</h2>
        <p className="mt-2 text-gray-500">اینجا بعداً از Figma ساخته می‌شود.</p>
      </main>
    </div>
  );
}