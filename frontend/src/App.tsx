import { Routes, Route, Navigate } from "react-router-dom";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import GoldPricePage from "./pages/GoldPricePage";
import NewSalePage from "./pages/NewSalePage";
import NewPurchasePage from "./pages/NewPurchasePage";
import InvoicesPage from "./pages/InvoicesPage";
import InventoryPage from "./pages/InventoryPage";
import PartiesPage from "./pages/PartiesPage";
import AccountPage from "./pages/AccountPage";
import PaymentsPage from "./pages/PaymentsPage";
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
];

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/gold-price" element={<GoldPricePage />} />
        <Route path="/sales/new" element={<NewSalePage />} />
        <Route path="/purchases/new" element={<NewPurchasePage />} />
        <Route path="/invoices" element={<InvoicesPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/parties" element={<PartiesPage />} />
        <Route path="/parties/:id" element={<AccountPage />} />
        <Route path="/payments" element={<PaymentsPage />} />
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