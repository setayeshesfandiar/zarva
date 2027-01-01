import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { getMe, logout, type User } from "../api/auth";
import { NAV } from "../nav";

export default function AppLayout() {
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
    <div className="flex min-h-screen bg-ivory text-espresso">
      <aside className="w-60 shrink-0 bg-forest text-ivory p-4 flex flex-col gap-1.5">
        <div className="px-3 pb-6 flex items-baseline gap-2">
          <span className="text-3xl font-bold">زروا</span>
          <span className="text-[11px] tracking-widest text-sand">ZARVA</span>
        </div>

        {NAV.filter((item) => !("ownerOnly" in item && item.ownerOnly) || user.role === "OWNER").map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              "px-3.5 py-3 rounded-xl text-sm border-r-[3px] " +
              (isActive
                ? "bg-forest-light border-gold font-medium"
                : "border-transparent text-sand hover:bg-forest-light/50")
            }
          >
            {item.label}
          </NavLink>
        ))}

        <div className="mt-auto pt-4 border-t border-forest-light px-3.5 text-sm">
          <div className="text-sand">{user.full_name}</div>
          <button onClick={handleLogout} className="mt-2 text-gold">
            خروج
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 px-10 py-8">
        <Outlet context={user} />
      </main>
    </div>
  );
}
