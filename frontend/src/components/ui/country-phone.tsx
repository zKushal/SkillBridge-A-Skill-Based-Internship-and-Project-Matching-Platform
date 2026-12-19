"use client";
import * as React from "react";
import { ChevronDown } from "lucide-react";
import { COUNTRIES, findCountryByCode, findCountryByName, formatPhoneValue, parsePhoneValue, type CountryData } from "@/lib/countries";
import { cn } from "@/lib/utils";

/**
 * Flag image (from the flag-icons package). Emoji flags are not used because Windows shows them as two letters.
 */
export function Flag({ code, className }: { code: string; className?: string }) {
  return <span aria-hidden className={cn(`fi fi-${code.toLowerCase()} shrink-0 rounded-[2px]`, className)} />;
}

const box =
  "flex h-9 items-center gap-2 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30 disabled:bg-slate-50 disabled:text-slate-500 aria-[invalid=true]:border-red-500";

/** Searchable country dropdown. With `dial` the button shows the calling code, as used in front of a phone number. */
function CountryPicker({ id, value, onPick, onClear, clearLabel, dial = false, disabled, invalid, onBlur, placeholder = "Select country", className }: {
  id?: string; value?: CountryData; onPick: (c: CountryData) => void; onClear?: () => void; clearLabel?: string; dial?: boolean;
  disabled?: boolean; invalid?: boolean; onBlur?: () => void; placeholder?: string; className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const [q, setQ] = React.useState("");
  const [active, setActive] = React.useState(0);
  const wrap = React.useRef<HTMLDivElement>(null);
  const listRef = React.useRef<HTMLUListElement>(null);
  const button = React.useRef<HTMLButtonElement>(null);
  const listId = React.useId();

  const term = q.trim().toLowerCase();
  const digits = term.replace(/\D/g, "");
  const items = React.useMemo(() => (term
    ? COUNTRIES.filter((c) => c.name.toLowerCase().includes(term) || c.code.toLowerCase() === term || (!!digits && c.dialCode.replace(/\D/g, "").startsWith(digits)))
    : COUNTRIES), [term, digits]);

  React.useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (wrap.current && !wrap.current.contains(e.target as Node)) { setOpen(false); onBlur?.(); } };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open, onBlur]);
  React.useEffect(() => {
    listRef.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const show = () => {
    setQ("");
    const i = value ? COUNTRIES.indexOf(value) : 0;
    setActive(i < 0 ? 0 : i);
    setOpen(true);
  };
  const done = () => { setOpen(false); button.current?.focus(); };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, items.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === "Enter") { e.preventDefault(); if (items[active]) { onPick(items[active]); done(); } }
    else if (e.key === "Escape" || e.key === "Tab") { if (e.key === "Escape") e.preventDefault(); done(); }
  };

  return (
    <div ref={wrap} className={cn("relative", className)}>
      <button ref={button} id={id} type="button" disabled={disabled} aria-invalid={invalid || undefined} aria-haspopup="listbox" aria-expanded={open}
        aria-label={dial ? `Country code${value ? `: ${value.name} ${value.dialCode}` : ""}` : undefined}
        className={cn(box, "w-full justify-between text-left")} onClick={() => (open ? setOpen(false) : show())}
        onKeyDown={(e) => { if (!open && (e.key === "ArrowDown" || e.key === "Enter" || e.key === " ")) { e.preventDefault(); show(); } }}>
        {value ? (
          <span className="flex min-w-0 items-center gap-2">
            <Flag code={value.code} />
            <span className="truncate">{dial ? value.dialCode : value.name}</span>
          </span>
        ) : <span className="truncate text-slate-400">{placeholder}</span>}
        <ChevronDown className="h-4 w-4 shrink-0 text-slate-400" />
      </button>
      {open && (
        <div className={cn("absolute z-30 mt-1 rounded-md border border-slate-200 bg-white shadow-lg", dial ? "w-72" : "w-full min-w-[16rem]")}>
          <div className="p-2">
            <input autoFocus value={q} placeholder={dial ? "Search country or code" : "Search country"} aria-label="Search country"
              role="combobox" aria-expanded aria-controls={listId} aria-activedescendant={items[active] ? `${listId}-${items[active].code}` : undefined}
              className="h-8 w-full rounded border border-slate-300 px-2 text-sm focus:border-brand-500 focus:outline-none"
              onChange={(e) => { setQ(e.target.value); setActive(0); }} onKeyDown={onKey} />
          </div>
          <ul ref={listRef} id={listId} role="listbox" className="max-h-64 overflow-auto py-1 text-sm">
            {onClear && !term && (
              <li role="option" aria-selected={!value} className="cursor-pointer px-3 py-1.5 text-slate-500 hover:bg-slate-100"
                onMouseDown={(e) => e.preventDefault()} onClick={() => { onClear(); done(); }}>{clearLabel || "None"}</li>
            )}
            {items.map((c, i) => (
              <li key={c.code} id={`${listId}-${c.code}`} data-index={i} role="option" aria-selected={value?.code === c.code}
                className={cn("flex cursor-pointer items-center gap-2 px-3 py-1.5", i === active && "bg-slate-100", value?.code === c.code && "font-medium")}
                onMouseEnter={() => setActive(i)} onMouseDown={(e) => e.preventDefault()} onClick={() => { onPick(c); done(); }}>
                <Flag code={c.code} />
                <span className="flex-1 truncate">{c.name}</span>
                <span className="text-xs text-slate-500">{c.dialCode}</span>
              </li>
            ))}
            {!items.length && <li className="px-3 py-2 text-slate-500">No country found</li>}
          </ul>
        </div>
      )}
    </div>
  );
}

type ValueEvent = { target: { name?: string; value: string } };

export interface CountrySelectProps {
  id?: string;
  name?: string;
  /** The country name, e.g. "Nepal" (what the API stores). */
  value?: string | null;
  /** Called like a select's onChange: read `e.target.value`. */
  onChange?: (e: ValueEvent) => void;
  onBlur?: () => void;
  /** Offer an empty choice, for optional fields. */
  includeEmpty?: boolean;
  emptyLabel?: string;
  disabled?: boolean;
  className?: string;
  "aria-invalid"?: boolean;
}

/** Country dropdown with flags and search. Use it through react-hook-form's Controller, or with value/onChange. */
export function CountrySelect({ id, name, value, onChange, onBlur, includeEmpty = false, emptyLabel = "Select country", disabled, className, "aria-invalid": invalid }: CountrySelectProps) {
  const current = value ? COUNTRIES.find((c) => c.name.toLowerCase() === value.trim().toLowerCase()) : undefined;
  const emit = (v: string) => onChange?.({ target: { name, value: v } });
  return (
    <CountryPicker id={id} value={current} onPick={(c) => emit(c.name)} onClear={includeEmpty ? () => emit("") : undefined} clearLabel={emptyLabel}
      placeholder={emptyLabel} disabled={disabled} invalid={invalid} onBlur={onBlur} className={className} />
  );
}

export interface PhoneInputProps {
  id?: string;
  value?: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  defaultCountryName?: string;
  disabled?: boolean;
  className?: string;
  autoComplete?: string;
  "aria-invalid"?: boolean;
}

/**
 * Phone number with a flag and calling code in front. The value is "<code> <digits>", e.g. "+977 9812345678".
 * Only digits can be typed, up to the most digits allowed for the chosen country.
 */
export function PhoneInput({ id, value, onChange, onBlur, defaultCountryName = "Nepal", disabled, className, autoComplete = "tel-national", "aria-invalid": ariaInvalid }: PhoneInputProps) {
  const parsed = React.useMemo(() => parsePhoneValue(value, defaultCountryName), [value, defaultCountryName]);
  const [countryCode, setCountryCode] = React.useState(parsed.country.code);

  // Follow the value when it is loaded from the server, and the chosen country while no number is typed yet.
  React.useEffect(() => {
    if (value && value.trim().startsWith("+")) setCountryCode(parsed.country.code);
  }, [value, parsed.country.code]);
  React.useEffect(() => {
    if (!value) setCountryCode(findCountryByName(defaultCountryName).code);
  }, [defaultCountryName]); // eslint-disable-line react-hooks/exhaustive-deps

  const country = findCountryByCode(countryCode);
  const setDigits = (raw: string, c: CountryData = country) => {
    let d = raw.replace(/\D/g, "");
    if (!(c.example || "").startsWith("0")) d = d.replace(/^0+/, ""); // typed without the leading 0
    onChange(formatPhoneValue(c.dialCode, d.slice(0, c.maxDigits)));
  };

  return (
    <div className={cn("flex gap-2", className)}>
      <CountryPicker value={country} dial disabled={disabled} invalid={ariaInvalid} className="w-32 shrink-0"
        onPick={(c) => { setCountryCode(c.code); setDigits(parsed.nationalNumber, c); }} />
      <input id={id} type="tel" inputMode="numeric" autoComplete={autoComplete} disabled={disabled} aria-invalid={ariaInvalid || undefined}
        maxLength={country.maxDigits} placeholder={country.example || "0".repeat(country.minDigits)}
        value={parsed.nationalNumber} onChange={(e) => setDigits(e.target.value)} onBlur={onBlur}
        className={cn(box, "w-full min-w-0 placeholder:text-slate-400")} />
    </div>
  );
}
