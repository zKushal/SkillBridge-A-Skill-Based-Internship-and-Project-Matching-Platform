"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { label as human } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, Spinner } from "@/components/ui/misc";

export type FieldDef = {
  name: string; label: string; type?: "text" | "textarea" | "number" | "date" | "select" | "checkbox" | "list" | "url" | "email";
  options?: string[]; required?: boolean; hint?: string; placeholder?: string; full?: boolean;
  /** convert stored item value to form value */
  from?: (item: Record<string, unknown>) => unknown;
};

type Item = Record<string, unknown> & { id: string };

function toForm(fields: FieldDef[], item?: Item): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of fields) {
    const raw = item ? (f.from ? f.from(item) : item[f.name]) : undefined;
    if (f.type === "checkbox") out[f.name] = Boolean(raw);
    else if (f.type === "list") out[f.name] = Array.isArray(raw) ? raw.join(", ") : (raw as string) || "";
    else out[f.name] = raw ?? (f.type === "select" && f.options ? (f.required ? f.options[0] : "") : "");
  }
  return out;
}

function toBody(fields: FieldDef[], v: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of fields) {
    const x = v[f.name];
    if (f.type === "checkbox") out[f.name] = Boolean(x);
    else if (f.type === "list") out[f.name] = String(x || "").split(",").map((s) => s.trim()).filter(Boolean);
    else if (f.type === "number") out[f.name] = x === "" || x == null ? null : Number(x);
    else out[f.name] = x === "" ? null : x;
  }
  return out;
}

export function CrudForm({ fields, value, onChange }: { fields: FieldDef[]; value: Record<string, unknown>; onChange: (v: Record<string, unknown>) => void }) {
  const set = (k: string, x: unknown) => onChange({ ...value, [k]: x });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {fields.map((f) => {
        const id = `f-${f.name}`;
        const common = { id, required: f.required, placeholder: f.placeholder };
        const v = value[f.name];
        let control: React.ReactNode;
        switch (f.type) {
          case "textarea": control = <Textarea {...common} value={String(v ?? "")} onChange={(e) => set(f.name, e.target.value)} />; break;
          case "select": control = (
            <Select {...common} value={String(v ?? "")} onChange={(e) => set(f.name, e.target.value)}>
              {!f.required && <option value="">—</option>}
              {f.options?.map((o) => <option key={o} value={o}>{human(o)}</option>)}
            </Select>); break;
          case "checkbox": return <div key={f.name} className={f.full ? "sm:col-span-2" : "flex items-end"}><Checkbox id={id} label={f.label} checked={Boolean(v)} onChange={(e) => set(f.name, e.target.checked)} /></div>;
          default: control = <Input {...common} type={f.type === "list" ? "text" : f.type || "text"} value={String(v ?? "")} onChange={(e) => set(f.name, e.target.value)} />;
        }
        return <Field key={f.name} label={f.label} htmlFor={id} required={f.required} hint={f.hint ?? (f.type === "list" ? "Comma separated" : undefined)} className={f.full || f.type === "textarea" ? "sm:col-span-2" : ""}>{control}</Field>;
      })}
    </div>
  );
}

export function CrudSection({ title, description, listUrl, itemUrl, createUrl, queryKey, fields, render, emptyText, extraActions, canCreate = true }: {
  title: string; description?: string; listUrl: string; itemUrl: (id: string) => string; createUrl?: string; queryKey: unknown[];
  fields: FieldDef[]; render: (item: Item) => React.ReactNode; emptyText: string;
  extraActions?: (item: Item) => React.ReactNode; canCreate?: boolean;
}) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey, queryFn: () => api.get<Item[] | { items: Item[] }>(listUrl) });
  const items: Item[] = Array.isArray(list.data) ? list.data : list.data?.items || [];
  const [editing, setEditing] = React.useState<Item | null | "new">(null);
  const [form, setForm] = React.useState<Record<string, unknown>>({});
  const [err, setErr] = React.useState<string | null>(null);
  const [deleting, setDeleting] = React.useState<Item | null>(null);
  const invalidate = () => { qc.invalidateQueries({ queryKey }); qc.invalidateQueries({ queryKey: ["student-analytics"] }); qc.invalidateQueries({ queryKey: ["completion"] }); };
  const save = useMutation({
    mutationFn: () => editing === "new" ? api.post(createUrl || listUrl, toBody(fields, form)) : api.put(itemUrl((editing as Item).id), toBody(fields, form)),
    onSuccess: () => { toast.success("Saved"); setEditing(null); invalidate(); },
    onError: (e) => setErr(errorMessage(e)),
  });
  const del = useMutation({ mutationFn: (id: string) => api.del(itemUrl(id)), onSuccess: () => { toast.success("Deleted"); setDeleting(null); invalidate(); } });
  const open = (item: Item | "new") => { setErr(null); setForm(toForm(fields, item === "new" ? undefined : item)); setEditing(item); };
  return (
    <Card>
      <CardHeader title={title} description={description} action={canCreate && <Button size="sm" onClick={() => open("new")}><Plus /> Add</Button>} />
      <CardBody>
        {list.isLoading ? <Spinner /> : list.error ? <ErrorState error={list.error} /> : items.length ? (
          <ul className="divide-y divide-slate-100">{items.map((it) => (
            <li key={it.id} className="flex items-start justify-between gap-3 py-3">
              <div className="min-w-0 flex-1">{render(it)}</div>
              <div className="flex shrink-0 gap-1">
                {extraActions?.(it)}
                <Button size="icon" variant="ghost" onClick={() => open(it)} aria-label="Edit"><Pencil /></Button>
                <Button size="icon" variant="ghost" onClick={() => setDeleting(it)} aria-label="Delete"><Trash2 /></Button>
              </div>
            </li>))}</ul>
        ) : <EmptyState title={emptyText} />}
      </CardBody>
      <Dialog open={editing !== null} onOpenChange={(o) => !o && setEditing(null)} title={editing === "new" ? `Add ${title.toLowerCase()}` : `Edit ${title.toLowerCase()}`} wide
        footer={<><Button variant="outline" onClick={() => setEditing(null)}>Cancel</Button><Button loading={save.isPending} onClick={() => { setErr(null); save.mutate(); }}>Save</Button></>}>
        {err && <Alert tone="red" className="mb-4">{err}</Alert>}
        <CrudForm fields={fields} value={form} onChange={setForm} />
      </Dialog>
      <ConfirmDialog open={!!deleting} onOpenChange={(o) => !o && setDeleting(null)} title="Delete this item?" destructive confirmLabel="Delete" loading={del.isPending} onConfirm={() => deleting && del.mutate(deleting.id)} />
    </Card>
  );
}

export function UploadButton({ url, accept, field = "file", label = "Upload", onDone, extra }: { url: string; accept: string; field?: string; label?: string; onDone?: () => void; extra?: Record<string, string> }) {
  const ref = React.useRef<HTMLInputElement>(null);
  const m = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append(field, f); Object.entries(extra || {}).forEach(([k, v]) => fd.append(k, v)); return api.post(url, fd); },
    onSuccess: () => { toast.success("Uploaded"); onDone?.(); },
  });
  return (
    <>
      <input ref={ref} type="file" accept={accept} className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) m.mutate(f); e.target.value = ""; }} />
      <Button size="sm" variant="outline" loading={m.isPending} onClick={() => ref.current?.click()}>{label}</Button>
    </>
  );
}
