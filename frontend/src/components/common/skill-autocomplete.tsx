"use client";
import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Input } from "@/components/ui/form";

type S = { id: string; name: string; category: string | null; aliases: string[] };

/** Text input with taxonomy suggestions; free text is allowed (the backend normalizes or queues it for review). */
export function SkillAutocomplete({ value, onChange, onPick, placeholder = "Type a skill, e.g. JS, React.js, ML", id }: {
  value: string; onChange: (v: string) => void; onPick?: (v: string) => void; placeholder?: string; id?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const [term, setTerm] = React.useState(value);
  React.useEffect(() => { const t = setTimeout(() => setTerm(value), 200); return () => clearTimeout(t); }, [value]);
  const r = useQuery({ queryKey: ["skill-search", term], queryFn: () => api.get<S[]>("/skills", { q: term, limit: 8 }), enabled: term.trim().length >= 1 });
  const listId = React.useId();
  return (
    <div className="relative">
      <Input id={id} value={value} placeholder={placeholder} autoComplete="off" role="combobox" aria-expanded={open} aria-controls={listId}
        onChange={(e) => { onChange(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)} />
      {open && !!r.data?.length && value.trim() && (
        <ul id={listId} role="listbox" className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-md border border-slate-200 bg-white py-1 text-sm shadow-lg">
          {r.data.map((s) => (
            <li key={s.id} role="option" aria-selected={false}>
              <button type="button" className="flex w-full items-center justify-between px-3 py-1.5 text-left hover:bg-slate-50"
                onMouseDown={(e) => e.preventDefault()} onClick={() => { onChange(s.name); onPick?.(s.name); setOpen(false); }}>
                <span>{s.name}</span><span className="text-xs text-slate-400">{s.category}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
