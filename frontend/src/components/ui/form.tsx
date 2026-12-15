"use client";
import * as React from "react";
import { cn } from "@/lib/utils";

const base =
  "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30 disabled:bg-slate-50 disabled:text-slate-500 aria-[invalid=true]:border-red-500";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...p }, ref) => <input ref={ref} className={cn(base, "h-9", className)} {...p} />,
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, rows = 4, ...p }, ref) => <textarea ref={ref} rows={rows} className={cn(base, className)} {...p} />,
);
Textarea.displayName = "Textarea";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, ...p }, ref) => (
    <select ref={ref} className={cn(base, "h-9 pr-8", className)} {...p}>{children}</select>
  ),
);
Select.displayName = "Select";

export function Label({ className, ...p }: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cn("text-sm font-medium text-slate-700", className)} {...p} />;
}

export function Field({ label, htmlFor, error, hint, required, children, className }: {
  label?: React.ReactNode; htmlFor?: string; error?: string; hint?: React.ReactNode; required?: boolean;
  children: React.ReactNode; className?: string;
}) {
  // Associate the label with its control even when no explicit id was given (accessibility + testability).
  const auto = React.useId();
  let control = children;
  let forId = htmlFor;
  if (!forId && label && React.isValidElement(children) && (typeof children.type === "string" || children.type === Input || children.type === Select || children.type === Textarea)) {
    const el = children as React.ReactElement<{ id?: string }>;
    forId = el.props.id || auto;
    if (!el.props.id) control = React.cloneElement(el, { id: forId });
  }
  return (
    <div className={cn("space-y-1.5", className)}>
      {label && <Label htmlFor={forId}>{label}{required && <span className="text-red-600"> *</span>}</Label>}
      {control}
      {hint && !error && <p className="text-xs text-slate-500">{hint}</p>}
      {error && <p className="text-xs text-red-600" role="alert">{error}</p>}
    </div>
  );
}

export const Checkbox = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement> & { label?: React.ReactNode }>(
  ({ label, className, id, ...p }, ref) => {
    const auto = React.useId();
    const cid = id || auto;
    return (
      <div className={cn("flex items-start gap-2", className)}>
        <input ref={ref} id={cid} type="checkbox" className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500" {...p} />
        {label && <label htmlFor={cid} className="text-sm text-slate-700">{label}</label>}
      </div>
    );
  },
);
Checkbox.displayName = "Checkbox";
