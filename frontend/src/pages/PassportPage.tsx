import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { QRCodeSVG } from "qrcode.react";
import { ApiException } from "../api/client";
import {
  CATEGORY_LABEL,
  MOVEMENT_LABEL,
  getInventoryItem,
  listItemEvents,
  qrIdFor,
  type InventoryItem,
  type ItemEvent,
} from "../api/inventory";
import { listInvoices, type Invoice } from "../api/invoices";
import { messageFor } from "../api/errors";
import { Card, PageHeader, btnPrimary, btnSecondary } from "../components/ui";
import { formatDate, formatWeight } from "../utils/format";

const STATUS_LABEL = {
  AVAILABLE: "موجود",
  SOLD: "فروخته‌شده",
  RETURNED: "بازگشتی",
};

// پنجره چاپ را با DOM API می‌سازد؛ داده‌ها هرگز به‌عنوان HTML تفسیر نمی‌شوند.
function printLabel(svgElement: SVGSVGElement, code: string, detail: string): boolean {
  const w = window.open("", "_blank", "width=420,height=560");
  if (!w) return false;
  w.opener = null;

  const doc = w.document;
  doc.documentElement.lang = "fa";
  doc.documentElement.dir = "rtl";
  doc.title = code;

  const style = doc.createElement("style");
  style.textContent =
    "body{font-family:Vazirmatn,Tahoma,sans-serif;text-align:center;margin:24px}" +
    "svg{width:220px;height:220px}" +
    ".code{font-size:20px;font-weight:700;margin-top:8px;direction:ltr}" +
    ".d{font-size:13px;margin-top:4px;color:#444}";
  doc.head.appendChild(style);

  const svg = doc.importNode(svgElement, true);
  const codeNode = doc.createElement("div");
  codeNode.className = "code";
  codeNode.textContent = code;
  const detailNode = doc.createElement("div");
  detailNode.className = "d";
  detailNode.textContent = detail;

  doc.body.replaceChildren(svg, codeNode, detailNode);
  w.focus();
  w.setTimeout(() => w.print(), 300);
  return true;
}

function Row(props: { label: string; value: string }) {
  return (
    <div className="flex justify-between py-2.5 border-b border-sand text-sm">
      <span className="text-muted">{props.label}</span>
      <b>{props.value}</b>
    </div>
  );
}

export default function PassportPage() {
  const { id } = useParams();
  const qrRef = useRef<HTMLDivElement>(null);

  const [item, setItem] = useState<InventoryItem | null>(null);
  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [moves, setMoves] = useState<ItemEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [printError, setPrintError] = useState("");

  useEffect(() => {
    getInventoryItem(Number(id))
      .then(setItem)
      .catch((e) => {
        if (e instanceof ApiException && e.status === 404) {
          setError("قطعه‌ی موردنظر پیدا نشد.");
        } else {
          setError(messageFor(e));
        }
      })
      .finally(() => setLoading(false));
    listInvoices()
      .then(setInvoices)
      .catch(() => undefined);
    listItemEvents(Number(id))
      .then(setMoves)
      .catch(() => undefined);
  }, [id]);

  if (loading) return <p className="p-8">در حال بارگذاری...</p>;

  if (!item) {
    return (
      <div className="flex flex-col gap-4">
        <PageHeader title="شناسنامه دیجیتال" />
        <div className="rounded-xl bg-red-50 text-red-800 p-4 text-sm">
          {error === "" ? "خطایی رخ داد." : error}
        </div>
        <Link to="/inventory" className={btnSecondary + " w-fit"}>
          بازگشت به موجودی
        </Link>
      </div>
    );
  }

  const qrUrl = window.location.origin + "/qr/" + qrIdFor(item);

  // سوابق: فقط چیزهایی که داده‌اش را داریم
  const events: { text: string; date: string }[] = [];
  events.push({ text: "ثبت قطعه در موجودی", date: item.created_at });
  if (item.purchase_invoice) {
    events.push({ text: "خرید با فاکتور " + item.purchase_invoice, date: item.created_at });
  }
  const sale = invoices
    ? invoices.find(
        (i) =>
          i.kind === "SALE" &&
          i.description !== undefined &&
          i.description.includes(item.code)
      )
    : undefined;
  if (sale) {
    events.push({ text: "فروش با فاکتور " + sale.invoice_number, date: sale.created_at });
  }

  const shownEvents =
    moves.length > 0
      ? moves.map((movement) => ({
          text:
            (MOVEMENT_LABEL[movement.type] ?? movement.type) +
            (movement.type === "ADJUSTMENT" && movement.reason
              ? " · " + movement.reason
              : ""),
          date: movement.created_at,
        }))
      : events;

  function handlePrint() {
    setPrintError("");
    if (!item || !qrRef.current) return;
    const detail =
      CATEGORY_LABEL[item.category] +
      " · " +
      formatWeight(item.weight_grams) +
      " گرم · عیار " +
      item.carat.toLocaleString("fa-IR");
    const svg = qrRef.current.querySelector("svg");
    if (!svg) return;
    const ok = printLabel(svg, item.code, detail);
    if (!ok) setPrintError("پنجره‌ی چاپ مسدود شد. اجازه‌ی نمایش پنجره‌ی بازشو را بدهید.");
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="شناسنامه دیجیتال"
        subtitle={"قطعه " + item.code}
        actions={
          <>
            <button type="button" onClick={handlePrint} className={btnPrimary}>
              چاپ QR Code
            </button>
            <Link to="/inventory" className={btnSecondary}>
              بازگشت به موجودی
            </Link>
          </>
        }
      />

      {printError && (
        <div className="rounded-xl bg-[#F3E6C8] text-[#6B4E12] p-3 text-sm">{printError}</div>
      )}

      <div className="flex flex-wrap items-start gap-4">
        <div className="flex-1 min-w-[260px] bg-white rounded-2xl px-6 py-5 shadow-card flex flex-col items-center gap-3.5">
          <div ref={qrRef} className="p-3 border border-sand rounded-xl">
            <QRCodeSVG
              value={qrUrl}
              size={200}
              level="M"
              fgColor="#263C33"
              bgColor="#FFFFFF"
            />
          </div>
          <div className="text-[13px] text-muted text-center">
            با اسکن این کد شناسنامه قطعه باز می‌شود
          </div>
        </div>

        <div className="flex-[2] min-w-[360px] flex flex-col gap-4">
          <Card compact>
            <h2 className="text-lg font-bold">اطلاعات قطعه</h2>
            <div className="mt-2">
              <Row label="شناسه اختصاصی" value={item.code} />
              <Row label="نوع طلا" value={CATEGORY_LABEL[item.category]} />
              <Row label="وزن" value={formatWeight(item.weight_grams) + " گرم"} />
              <Row label="عیار" value={item.carat.toLocaleString("fa-IR")} />
              <Row label="تاریخ ثبت" value={formatDate(item.created_at)} />
              <Row label="وضعیت" value={STATUS_LABEL[item.status]} />
            </div>
          </Card>

          <Card compact className="flex flex-col gap-3.5">
            <h2 className="text-lg font-bold">سوابق مرتبط</h2>
            {shownEvents.map((ev, idx) => (
              <div key={idx} className="flex gap-3 items-start">
                <div className="w-2.5 h-2.5 rounded-full bg-gold mt-1.5 shrink-0" />
                <div>
                  <div className="text-sm">{ev.text}</div>
                  <div className="text-xs text-muted">{formatDate(ev.date)}</div>
                </div>
              </div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}