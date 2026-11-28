import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../api/auth";
import { ApiException } from "../api/client";

const MESSAGES: Record<string, string> = {
  INVALID_CREDENTIALS: "نام کاربری یا رمز عبور اشتباه است.",
  NETWORK_ERROR: "اتصال به سرور برقرار نشد.",
};

export default function LoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(username, password);
      navigate("/dashboard");
    } catch (err) {
      if (err instanceof ApiException) {
        setError(MESSAGES[err.error.code] ?? "خطایی رخ داد. دوباره تلاش کنید.");
      } else {
        setError("خطایی رخ داد. دوباره تلاش کنید.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm bg-white rounded-2xl shadow p-8 space-y-4"
      >
        <h1 className="text-3xl font-bold text-amber-600 text-center">زروا</h1>
        <p className="text-center text-gray-500">ورود به حساب</p>

        <input
          className="w-full border rounded-lg p-3"
          placeholder="نام کاربری"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
        <input
          type="password"
          className="w-full border rounded-lg p-3"
          placeholder="رمز عبور"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />

        {error && <p className="text-red-600 text-sm">{error}</p>}

        <button
          type="submit"
          disabled={loading || !username || !password}
          className="w-full bg-amber-600 text-white rounded-lg p-3 font-bold disabled:opacity-50"
        >
          {loading ? "در حال ورود..." : "ورود"}
        </button>
      </form>
    </div>
  );
}