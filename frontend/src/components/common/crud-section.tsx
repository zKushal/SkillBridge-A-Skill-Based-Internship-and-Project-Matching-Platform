"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ApiError, api, errorMessage, fieldErrorText } from "@/lib/api";
import { label as human } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, Spinner } from "@/components/ui/misc";

export type FieldDef = {
  name: string; label: string; type?: "text" | "textarea" | "number" | "date" | "select" | "checkbox" | "list" | "url" | "email";
  options?: string[]; required?: boolean; hint?: string; placeholder?: string; full?: boolean; min?: string | number; max?: string | number; step?: string | number; maxLength?: number;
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

type Errors = Record<string, string>;

/** Checks the form before it is sent, in the same plain words the server uses. */
export function checkForm(fields: FieldDef[], v: Record<string, unknown>): Errors {
  const out: Errors = {};
  for (const f of fields) {
    const x = v[f.name];
    const blank = x == null || String(x).trim() === "";
    if (f.type === "checkbox") continue;
    if (f.required && blank) out[f.name] = `${f.label} is required.`;
    else if (f.type === "number" && !blank && !Number.isFinite(Number(x)))
      out[f.name] = /year$/i.test(f.name) ? `${f.label} must be a year, like 2022.` : `${f.label} must be a number.`;
    else if (f.type === "number" && !blank && Number.isFinite(Number(x))) {
      const n = Number(x);
      if (/year$/i.test(f.name)) { if (n < 1900 || n > 2100) out[f.name] = `${f.label} must be a valid year.`; }
      else if (n < 0) out[f.name] = `${f.label} cannot be negative.`;
    }
  }
  return out;
}

/** Splits a server error into messages for the boxes on this form and one line for everything else. */
function serverErrors(fields: FieldDef[], e: unknown): { byField: Errors; general: string | null } {
  if (!(e instanceof ApiError) || !e.fieldErrors.length) return { byField: {}, general: errorMessage(e) };
  const names = new Set(fields.map((f) => f.name));
  const byField: Errors = {};
  const rest: string[] = [];
  for (const fe of e.fieldErrors) {
    const name = fe.field.split(".").pop() || "";
    if (names.has(name) && !byField[name]) byField[name] = fieldErrorText({ field: "", message: fe.message });
    else if (!names.has(name)) rest.push(fieldErrorText(fe));
  }
  return { byField, general: rest.length ? Array.from(new Set(rest)).join(" ") : null };
}

export function CrudForm({ fields, value, onChange, errors = {} }: { fields: FieldDef[]; value: Record<string, unknown>; onChange: (v: Record<string, unknown>) => void; errors?: Errors }) {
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
          case "checkbox": return <div key={f.name} className={f.full ? "sm:col-span-2" : "flex items-end"}><Checkbox id={id} label={f.label} checked={Boolean(v)} onChange={(e) => set(f.name, e.target.checked)} />{errors[f.name] && <p className="mt-1 text-xs text-red-600" role="alert">{errors[f.name]}</p>}</div>;
          default: {
            const isYear = f.type === "number" && /year$/i.test(f.name);
            const isDate = f.type === "date";
            const today = new Date().toISOString().slice(0, 10);
            const futureOnly = isDate && /available_from|deadline/i.test(f.name);
            const min = f.type === "number" ? (isYear ? 1900 : 0) : isDate ? (futureOnly ? today : "1900-01-01") : undefined;
            const max = isDate ? "2100-12-31" : undefined;
            control = <Input {...common} type={isDate ? "date" : f.type === "list" ? "text" : f.type || "text"} min={min} max={max} step={f.type === "number" ? (isYear ? 1 : "any") : undefined} value={String(v ?? "")} onChange={(e) => {
              const nv = e.target.value;
              if (f.type === "number" && nv !== "" && Number(nv) < 0) return;
              set(f.name, nv);
            }} onKeyDown={f.type === "number" ? (e) => { if (["-", "e", "E", "+"].includes(e.key)) e.preventDefault(); } : undefined} />;
          }
        }
        return <Field key={f.name} label={f.label} htmlFor={id} required={f.required} error={errors[f.name]} hint={f.hint ?? (f.type === "list" ? "Comma separated" : undefined)} className={f.full || f.type === "textarea" ? "sm:col-span-2" : ""}>{control}</Field>;
      })}
    </div>
  );
}

export function CrudSection({ title, description, listUrl, itemUrl, createUrl, queryKey, fields, render, emptyText, extraActions, canCreate = true, fileUpload }: {
  title: string; description?: string; listUrl: string; itemUrl: (id: string) => string; createUrl?: string; queryKey: unknown[];
  fields: FieldDef[]; render: (item: Item) => React.ReactNode; emptyText: string;
  extraActions?: (item: Item) => React.ReactNode; canCreate?: boolean;
  fileUpload?: { url: (id: string) => string; accept?: string; label?: string };
}) {
  const qc = useQueryClient();
  const [file, setFile] = React.useState<File | null>(null);
  const list = useQuery({ queryKey, queryFn: () => api.get<Item[] | { items: Item[] }>(listUrl) });
  const items: Item[] = Array.isArray(list.data) ? list.data : list.data?.items || [];
  const [editing, setEditing] = React.useState<Item | null | "new">(null);
  const [form, setForm] = React.useState<Record<string, unknown>>({});
  const [err, setErr] = React.useState<string | null>(null);
  const [fieldErrs, setFieldErrs] = React.useState<Errors>({});
  const [deleting, setDeleting] = React.useState<Item | null>(null);
  const invalidate = () => { qc.invalidateQueries({ queryKey }); qc.invalidateQueries({ queryKey: ["student-analytics"] }); qc.invalidateQueries({ queryKey: ["completion"] }); };
  const save = useMutation({
    mutationFn: async () => {
      const saved = await (editing === "new" ? api.post<Item>(createUrl || listUrl, toBody(fields, form)) : api.put<Item>(itemUrl((editing as Item).id), toBody(fields, form)));
      if (file && fileUpload && saved?.id) {
        const fd = new FormData();
        fd.append("file", file);
        await api.post(fileUpload.url(saved.id), fd);
      }
      return saved;
    },
    onSuccess: () => { toast.success("Saved"); setFile(null); setEditing(null); invalidate(); },
    onError: (e) => {
      const { byField, general } = serverErrors(fields, e);
      setFieldErrs(byField);
      setErr(general ?? (Object.keys(byField).length ? "Please fix the fields marked in red." : null));
    },
  });
  const del = useMutation({ mutationFn: (id: string) => api.del(itemUrl(id)), onSuccess: () => { toast.success("Deleted"); setDeleting(null); invalidate(); } });
  const submit = () => {
    const found = checkForm(fields, form);
    setFieldErrs(found);
    if (Object.keys(found).length) { setErr("Please fix the fields marked in red."); return; }
    setErr(null); save.mutate();
  };
  const change = (v: Record<string, unknown>) => {
    // Clear a box's message as soon as the person edits it.
    setFieldErrs((cur) => Object.fromEntries(Object.entries(cur).filter(([k]) => v[k] === form[k])));
    setForm(v);
  };
  const open = (item: Item | "new") => { setErr(null); setFieldErrs({}); setFile(null); setForm(toForm(fields, item === "new" ? undefined : item)); setEditing(item); };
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
        footer={<><Button variant="outline" onClick={() => setEditing(null)}>Cancel</Button><Button loading={save.isPending} onClick={submit}>Save</Button></>}>
        {err && <Alert tone="red" className="mb-4">{err}</Alert>}
        <CrudForm fields={fields} value={form} onChange={change} errors={fieldErrs} />
        {fileUpload && (
          <div className="mt-4">
            <Field label={fileUpload.label || "Upload file"} htmlFor="crud-file">
              <Input id="crud-file" type="file" accept={fileUpload.accept} onChange={(e) => setFile(e.target.files?.[0] || null)} />
            </Field>
          </div>
        )}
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
