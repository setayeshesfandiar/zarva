import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiException } from "../api/client";
import { findItemByQr } from "../api/inventory";
import { messageFor } from "../api/errors";
import { PageHeader, btnSecondary } from "../components/ui";

export default function QrLookupPage() {
  const { qrId } = useParams();
  const navigate = useNavigate();
  const [error, setError] = useState("");

  useEffect(() => {
    findItemByQr(qrId ?? "")
      .then((item) => navigate("/inventory/" + item.id, { replace: true }))
      .catch((e) => {
        if (e instanceof ApiException && e.status === 404) {
          setError("کد QR نامعتبر است یا قطعه‌ای برای آن پیدا نشد.");
        } else {
          setError(messageFor(e));
        }
      });
  }, [qrId, navigate]);

  if (error === "") return <p className="p-8">در حال بررسی کد...</p>;

  return (
    <div className="flex flex-col gap-4">
      <PageHeader title="بررسی QR Code" />
      <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">{error}</div>
      <Link to="/inventory" className={btnSecondary + " w-fit"}>
        بازگشت به موجودی
      </Link>
    </div>
  );
}