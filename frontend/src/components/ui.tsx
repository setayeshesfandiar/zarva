import type { ReactNode } from "react";

export const btnPrimary =
  "h-11 px-6 rounded-xl bg-forest text-ivory text-sm font-medium disabled:opacity-50 flex items-center justify-center";
export const btnSecondary =
  "h-11 px-6 rounded-xl border border-forest text-forest text-sm font-medium flex items-center justify-center";
export const inputClass =
  "w-full h-11 px-3.5 rounded-xl border border-sand bg-white text-sm text-espresso outline-none focus:border-2 focus:border-forest";

export function PageHeader(props: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 className="text-[26px] font-bold">{props.title}</h1>
        {props.subtitle && (
          <div className="mt-1 text-sm text-muted">{props.subtitle}</div>
        )}
      </div>
      {props.actions && <div className="flex gap-3">{props.actions}</div>}
    </header>
  );
}

export function Card(props: {
  children: ReactNode;
  accent?: boolean;
  compact?: boolean;
  className?: string;
}) {
  const pad = props.compact ? "px-6 py-5" : "p-6";
  const accent = props.accent ? " border-r-4 border-gold" : "";
  const extra = props.className ? " " + props.className : "";
  return (
    <div className={"bg-white rounded-2xl shadow-card " + pad + accent + extra}>
      {props.children}
    </div>
  );
}

const TONES = {
  success: "bg-[#DCE8DF] text-[#1F3A2C]",
  warning: "bg-[#F3E6C8] text-[#6B4E12]",
  neutral: "bg-[#EDE3D3] text-espresso",
};

export function Badge(props: {
  children: ReactNode;
  tone?: "success" | "warning" | "neutral";
}) {
  const tone = TONES[props.tone ?? "neutral"];
  return (
    <span className={"px-3 py-1 rounded-full text-xs " + tone}>
      {props.children}
    </span>
  );
}

export function Field(props: {
  label: string;
  error?: string;
  className?: string;
  children: ReactNode;
}) {
  const extra = props.className ? " " + props.className : "";
  return (
    <div className={"flex-1" + extra}>
      <label className="block">
        <span className="block text-[13px] mb-1.5">{props.label}</span>
        {props.children}
      </label>
      {props.error && <div className="mt-1 text-xs text-red-700">{props.error}</div>}
    </div>
  );
}