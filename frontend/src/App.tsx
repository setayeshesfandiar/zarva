import { Routes, Route, Navigate, Outlet, useOutletContext } from "react-router-dom";
import type { User } from "./api/auth";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import DashboardPage from "./pages/DashboardPage";
import GoldPricePage from "./pages/GoldPricePage";
import NewSalePage from "./pages/NewSalePage";
import NewPurchasePage from "./pages/NewPurchasePage";
import InvoicesPage from "./pages/InvoicesPage";
import InventoryPage from "./pages/InventoryPage";
import PassportPage from "./pages/PassportPage";
import QrLookupPage from "./pages/QrLookupPage";
import PartiesPage from "./pages/PartiesPage";
import AccountPage from "./pages/AccountPage";
import PaymentsPage from "./pages/PaymentsPage";
import ReportsPage from "./pages/ReportsPage";
import DailyClosingPage from "./pages/DailyClosingPage";
import SettingsPage from "./pages/SettingsPage";
import StaffPage from "./pages/StaffPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import AppLayout from "./components/AppLayout";
import { NAV } from "./nav";

const BUILT = [
  "/dashboard",
  "/gold-price",
  "/sales/new",
  "/purchases/new",
  "/invoices",
  "/inventory",
  "/parties",
  "/payments",
  "/reports",
  "/daily-closing",
  "/settings",
  "/staff",
];

function OwnerOnly() {
  const user = useOutletContext<User>();
  return user.role === "OWNER" ? <Outlet /> : <Navigate to="/dashboard" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/gold-price" element={<GoldPricePage />} />
        <Route path="/sales/new" element={<NewSalePage />} />
        <Route path="/purchases/new" element={<NewPurchasePage />} />
        <Route path="/invoices" element={<InvoicesPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/inventory/:id" element={<PassportPage />} />
        <Route path="/qr/:qrId" element={<QrLookupPage />} />
        <Route path="/parties" element={<PartiesPage />} />
        <Route path="/parties/:id" element={<AccountPage />} />
        <Route path="/payments" element={<PaymentsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route element={<OwnerOnly />}>
          <Route path="/daily-closing" element={<DailyClosingPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/staff" element={<StaffPage />} />
        </Route>
        {NAV.filter((n) => !BUILT.includes(n.to)).map((n) => (
          <Route
            key={n.to}
            path={n.to}
            element={<PlaceholderPage title={n.label} />}
          />
        ))}
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" />} />
    </Routes>
  );
}