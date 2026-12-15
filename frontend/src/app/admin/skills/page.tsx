"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { X } from "lucide-react";
import { api, errorMessage, type Paged } from "@/lib/api";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, EmptyState, ErrorState, PageHeader, Pagination, Spinner, Table, Td, Th } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

type Skill = {
  id: string; name: string; category_id: string | null; category: string | null; description: string | null; is_active: boolean; is_approved: boolean; source: string;
  merged_into_id: string | null; aliases: { id: string; alias: string }[]; relations: { id: string; related_skill_id: string; name: string; relation_type: string; strength: number }[];
  usage: { students: number; opportunities: number };
};
type Category = { id: string; name: string; slug: string; description: string | null; is_technical: boolean };
type Suggestion = { id: string; raw_name: string; source: string; occurrences: number; status: string; resolved_skill_id: string | null; created_at: string };

const useCategories = () => useQuery({ queryKey: ["admin-skill-cats"], queryFn: () => api.get<Category[]>("/admin/skill-categories") });

export default function Page() {
  return (
    <div>
      <PageHeader title="Skills taxonomy" description="Canonical skills, aliases and relationships used for normalization and matching. Changes take effect immediately." />
      <Tabs defaultValue="skills">
        <TabsList><TabsTrigger value="skills">Skills</TabsTrigger><TabsTrigger value="suggestions">Suggestions</TabsTrigger><TabsTrigger value="categories">Categories</TabsTrigger></TabsList>
        <TabsContent value="skills"><Skills /></TabsContent>
        <TabsContent value="suggestions"><Suggestions /></TabsContent>
        <TabsContent value="categories"><Categories /></TabsContent>
      </Tabs>
    </div>
  );
}

/** Small skill picker backed by the admin skill list. */
function SkillPicker({ value, onChange, exclude, placeholder = "Search skills" }: { value: Skill | null; onChange: (s: Skill | null) => void; exclude?: string; placeholder?: string }) {
  const [q, setQ] = React.useState("");
  const r = useQuery({ queryKey: ["admin-skill-pick", q], queryFn: () => api.get<Paged<Skill>>("/admin/skills", { q, page_size: 8 }), enabled: q.length > 0 });
  if (value) return <div className="flex items-center gap-2"><Badge tone="blue">{value.name}</Badge><Button size="sm" variant="ghost" onClick={() => onChange(null)}>Change</Button></div>;
  return (
    <div>
      <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} aria-label={placeholder} />
      {q && <div className="mt-1 max-h-48 overflow-auto rounded-md border border-slate-200 bg-white">{r.data?.items.filter((s) => s.id !== exclude).map((s) => (
        <button key={s.id} type="button" className="block w-full px-3 py-1.5 text-left text-sm hover:bg-slate-50" onClick={() => { onChange(s); setQ(""); }}>{s.name} <span className="text-xs text-slate-500">{s.category}</span></button>))}
        {r.data && !r.data.items.length && <p className="px-3 py-2 text-sm text-slate-500">No match</p>}</div>}
    </div>
  );
}

function Skills() {
  const [q, setQ] = React.useState("");
  const [cat, setCat] = React.useState("");
  const [approved, setApproved] = React.useState("");
  const [page, setPage] = React.useState(1);
  const [edit, setEdit] = React.useState<Skill | "new" | null>(null);
  const [merge, setMerge] = React.useState(false);
  const cats = useCategories();
  const r = useQuery({ queryKey: ["admin-skills", q, cat, approved, page], queryFn: () => api.get<Paged<Skill>>("/admin/skills", { q, category_id: cat, approved, page, page_size: 30 }) });
  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-2">
        <Input className="max-w-xs" placeholder="Search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search skills" />
        <Select className="max-w-xs" value={cat} onChange={(e) => { setCat(e.target.value); setPage(1); }} aria-label="Category"><option value="">All categories</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <Select className="max-w-[10rem]" value={approved} onChange={(e) => { setApproved(e.target.value); setPage(1); }} aria-label="Approval"><option value="">Any approval</option><option value="true">Approved</option><option value="false">Not approved</option></Select>
        <div className="ml-auto flex gap-2"><Button variant="outline" onClick={() => setMerge(true)}>Merge duplicates</Button><Button onClick={() => setEdit("new")}>Add skill</Button></div>
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Skill</Th><Th>Category</Th><Th>Aliases</Th><Th>Related</Th><Th>Used by</Th><Th>State</Th></tr></thead><tbody>{r.data.items.map((s) => (
          <tr key={s.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setEdit(s)}>
            <Td className="font-medium text-brand-700">{s.name}</Td><Td>{s.category || "—"}</Td>
            <Td className="max-w-xs text-xs">{s.aliases.map((a) => a.alias).join(", ") || "—"}</Td>
            <Td className="max-w-xs text-xs">{s.relations.map((x) => `${x.name} (${x.relation_type})`).join(", ") || "—"}</Td>
            <Td className="text-xs">{s.usage.students} students · {s.usage.opportunities} listings</Td>
            <Td>{!s.is_active ? <Badge>inactive</Badge> : !s.is_approved ? <Badge tone="amber">unapproved</Badge> : <Badge tone="green">active</Badge>}</Td>
          </tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No skills found" />}
      {r.data && <Pagination page={page} pageSize={30} total={r.data.total} onPage={setPage} />}
      {edit && <SkillDialog skill={edit === "new" ? null : edit} onClose={() => setEdit(null)} />}
      <MergeDialog open={merge} onOpenChange={setMerge} />
    </div>
  );
}

function SkillDialog({ skill, onClose }: { skill: Skill | null; onClose: () => void }) {
  const qc = useQueryClient();
  const cats = useCategories();
  const [cur, setCur] = React.useState<Skill | null>(skill);
  const [v, setV] = React.useState({ name: skill?.name || "", category_id: skill?.category_id || "", description: skill?.description || "", is_active: skill?.is_active ?? true, is_approved: skill?.is_approved ?? true, aliases: "" });
  const [alias, setAlias] = React.useState("");
  const [rel, setRel] = React.useState<Skill | null>(null);
  const [relType, setRelType] = React.useState("related");
  const [strength, setStrength] = React.useState("0.5");
  const inv = () => { qc.invalidateQueries({ queryKey: ["admin-skills"] }); };
  const done = (s: Skill) => { setCur(s); inv(); };
  const save = useMutation({
    mutationFn: () => {
      const body = { name: v.name, category_id: v.category_id || null, description: v.description || null, is_active: v.is_active, is_approved: v.is_approved, aliases: v.aliases.split(",").map((x) => x.trim()).filter(Boolean) };
      return cur ? api.put<Skill>(`/admin/skills/${cur.id}`, body) : api.post<Skill>("/admin/skills", body);
    },
    onSuccess: (s) => { toast.success("Skill saved"); done(s); },
  });
  const addAlias = useMutation({ mutationFn: () => api.post<Skill>(`/admin/skills/${cur!.id}/aliases`, { alias }), onSuccess: (s) => { setAlias(""); done(s); } });
  const delAlias = useMutation({ mutationFn: (id: string) => api.del<Skill>(`/admin/skills/${cur!.id}/aliases/${id}`), onSuccess: done });
  const addRel = useMutation({ mutationFn: () => api.post<Skill>(`/admin/skills/${cur!.id}/relations`, { related_skill_id: rel!.id, relation_type: relType, strength: Number(strength) }), onSuccess: (s) => { setRel(null); done(s); } });
  const delRel = useMutation({ mutationFn: (id: string) => api.del<Skill>(`/admin/skills/${cur!.id}/relations/${id}`), onSuccess: done });
  const err = save.error || addAlias.error || addRel.error || delAlias.error || delRel.error;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={cur ? `Edit ${cur.name}` : "Add skill"} wide footer={<Button loading={save.isPending} disabled={!v.name.trim()} onClick={() => save.mutate()}>{cur ? "Save changes" : "Create skill"}</Button>}>
      <div className="space-y-4">
        {err && <Alert tone="red">{errorMessage(err)}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Canonical name" required><Input value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field>
          <Field label="Category"><Select value={v.category_id} onChange={(e) => setV({ ...v, category_id: e.target.value })}><option value="">None</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></Field>
          <Field label="Description" className="sm:col-span-2"><Textarea rows={2} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} /></Field>
          {!cur && <Field label="Aliases (comma separated)" className="sm:col-span-2"><Input value={v.aliases} onChange={(e) => setV({ ...v, aliases: e.target.value })} placeholder="JS, ECMAScript" /></Field>}
          <Checkbox label="Active" checked={v.is_active} onChange={(e) => setV({ ...v, is_active: e.target.checked })} />
          <Checkbox label="Approved (shown in autocomplete)" checked={v.is_approved} onChange={(e) => setV({ ...v, is_approved: e.target.checked })} />
        </div>
        {cur && <>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Aliases</h3>
            <div className="mb-2 flex flex-wrap gap-1">{cur.aliases.map((a) => <Badge key={a.id}>{a.alias}<button aria-label={`Remove alias ${a.alias}`} onClick={() => delAlias.mutate(a.id)}><X className="h-3 w-3" /></button></Badge>)}{!cur.aliases.length && <span className="text-sm text-slate-500">None</span>}</div>
            <div className="flex gap-2"><Input value={alias} onChange={(e) => setAlias(e.target.value)} placeholder="New alias" aria-label="New alias" /><Button variant="outline" disabled={!alias.trim()} loading={addAlias.isPending} onClick={() => addAlias.mutate()}>Add</Button></div>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Related skills</h3>
            <p className="mb-2 text-xs text-slate-500">Related skills earn partial credit in matching (credit × strength). They never count as an exact match.</p>
            <ul className="mb-2 space-y-1 text-sm">{cur.relations.map((x) => <li key={x.id} className="flex items-center justify-between rounded border border-slate-100 px-2 py-1"><span>{x.name} · {x.relation_type} · strength {x.strength}</span><Button size="sm" variant="ghost" onClick={() => delRel.mutate(x.id)}>Remove</Button></li>)}</ul>
            <div className="grid gap-2 sm:grid-cols-4">
              <div className="sm:col-span-2"><SkillPicker value={rel} onChange={setRel} exclude={cur.id} placeholder="Related skill" /></div>
              <Select value={relType} onChange={(e) => setRelType(e.target.value)} aria-label="Relation type">{["related", "prerequisite", "parent"].map((t) => <option key={t} value={t}>{label(t)}</option>)}</Select>
              <Input type="number" min={0} max={1} step={0.05} value={strength} onChange={(e) => setStrength(e.target.value)} aria-label="Strength" />
            </div>
            <Button className="mt-2" size="sm" variant="outline" disabled={!rel} loading={addRel.isPending} onClick={() => addRel.mutate()}>Add relation</Button>
          </div>
        </>}
      </div>
    </Dialog>
  );
}

function MergeDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const [src, setSrc] = React.useState<Skill | null>(null);
  const [tgt, setTgt] = React.useState<Skill | null>(null);
  const m = useMutation({
    mutationFn: () => api.post("/admin/skills/merge", { source_id: src!.id, target_id: tgt!.id }),
    onSuccess: () => { toast.success("Skills merged; matches are being recalculated"); onOpenChange(false); setSrc(null); setTgt(null); qc.invalidateQueries({ queryKey: ["admin-skills"] }); },
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Merge duplicate skills" description="All student skills, listing requirements, aliases and relations move from the duplicate to the canonical skill. The duplicate's name becomes an alias. This cannot be undone automatically."
      footer={<Button variant="destructive" disabled={!src || !tgt || src.id === tgt.id} loading={m.isPending} onClick={() => m.mutate()}>Merge</Button>}>
      <div className="space-y-3">
        {m.error && <Alert tone="red">{errorMessage(m.error)}</Alert>}
        <Field label="Duplicate (will be retired)"><SkillPicker value={src} onChange={setSrc} placeholder="Duplicate skill" /></Field>
        <Field label="Canonical skill (kept)"><SkillPicker value={tgt} onChange={setTgt} exclude={src?.id} placeholder="Canonical skill" /></Field>
        {src && tgt && <p className="text-sm text-slate-600">{src.usage.students} student skill(s) and {src.usage.opportunities} listing requirement(s) will move to <b>{tgt.name}</b>. Where both exist, the higher proficiency / importance is kept.</p>}
      </div>
    </Dialog>
  );
}

function Suggestions() {
  const qc = useQueryClient();
  const cats = useCategories();
  const [status, setStatus] = React.useState("pending");
  const [mapFor, setMapFor] = React.useState<Suggestion | null>(null);
  const [target, setTarget] = React.useState<Skill | null>(null);
  const [catFor, setCatFor] = React.useState<Record<string, string>>({});
  const r = useQuery({ queryKey: ["admin-skill-sugs", status], queryFn: () => api.get<Suggestion[]>("/admin/skill-suggestions", { status }) });
  const m = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) => api.post(`/admin/skill-suggestions/${id}`, body),
    onSuccess: () => { toast.success("Suggestion processed"); setMapFor(null); setTarget(null); qc.invalidateQueries({ queryKey: ["admin-skill-sugs"] }); qc.invalidateQueries({ queryKey: ["admin-skills"] }); },
  });
  return (
    <div>
      <Alert tone="blue" className="mb-4">Skills typed by users that did not match the taxonomy. Approve genuine new skills, map variants to an existing skill (this merges them), or reject noise.</Alert>
      <Select className="mb-4 max-w-xs" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">{["pending", "approved", "mapped", "rejected"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? (
        <Card><Table><thead><tr><Th>Raw name</Th><Th>Source</Th><Th>Seen</Th><Th>Category</Th><Th>Actions</Th></tr></thead><tbody>{r.data.map((s) => (
          <tr key={s.id}><Td className="font-medium">{s.raw_name}</Td><Td>{label(s.source)}</Td><Td>{s.occurrences}×</Td>
            <Td>{status === "pending" && <Select className="h-8" value={catFor[s.id] || ""} onChange={(e) => setCatFor({ ...catFor, [s.id]: e.target.value })} aria-label="Category"><option value="">Keep</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>}</Td>
            <Td>{status === "pending" && <div className="flex gap-1">
              <Button size="sm" disabled={!s.resolved_skill_id} title={s.resolved_skill_id ? undefined : "No skill record attached"} onClick={() => m.mutate({ id: s.id, body: { action: "approve", category_id: catFor[s.id] || null } })}>Approve</Button>
              <Button size="sm" variant="outline" onClick={() => setMapFor(s)}>Map to…</Button>
              <Button size="sm" variant="destructive" onClick={() => m.mutate({ id: s.id, body: { action: "reject" } })}>Reject</Button></div>}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No suggestions" />}
      <Dialog open={!!mapFor} onOpenChange={(o) => !o && setMapFor(null)} title={`Map "${mapFor?.raw_name}" to an existing skill`} footer={<Button disabled={!target} loading={m.isPending} onClick={() => m.mutate({ id: mapFor!.id, body: { action: "map", target_skill_id: target!.id } })}>Map</Button>}>
        {m.error && <Alert tone="red" className="mb-3">{errorMessage(m.error)}</Alert>}
        <SkillPicker value={target} onChange={setTarget} exclude={mapFor?.resolved_skill_id || undefined} placeholder="Existing skill" />
      </Dialog>
    </div>
  );
}

function Categories() {
  const qc = useQueryClient();
  const cats = useCategories();
  const [edit, setEdit] = React.useState<Category | "new" | null>(null);
  const [v, setV] = React.useState({ name: "", description: "", is_technical: true });
  React.useEffect(() => { if (edit && edit !== "new") setV({ name: edit.name, description: edit.description || "", is_technical: edit.is_technical }); else if (edit === "new") setV({ name: "", description: "", is_technical: true }); }, [edit]);
  const m = useMutation({
    mutationFn: () => edit && edit !== "new" ? api.put(`/admin/skill-categories/${edit.id}`, v) : api.post("/admin/skill-categories", v),
    onSuccess: () => { toast.success("Category saved"); setEdit(null); qc.invalidateQueries({ queryKey: ["admin-skill-cats"] }); },
  });
  return (
    <div>
      <div className="mb-4 flex justify-end"><Button onClick={() => setEdit("new")}>Add category</Button></div>
      {cats.isLoading ? <Spinner /> : cats.error ? <ErrorState error={cats.error} /> : (
        <Card><CardBody className="p-0"><Table><thead><tr><Th>Name</Th><Th>Description</Th><Th>Kind</Th><Th /></tr></thead><tbody>{cats.data?.map((c) => (
          <tr key={c.id}><Td className="font-medium">{c.name}</Td><Td className="text-sm text-slate-600">{c.description || "—"}</Td><Td>{c.is_technical ? "Technical" : "Soft / domain"}</Td><Td><Button size="sm" variant="ghost" onClick={() => setEdit(c)}>Edit</Button></Td></tr>))}</tbody></Table></CardBody></Card>
      )}
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)} title={edit === "new" ? "Add category" : "Edit category"} footer={<Button loading={m.isPending} disabled={v.name.trim().length < 2} onClick={() => m.mutate()}>Save</Button>}>
        <div className="space-y-3">
          {m.error && <Alert tone="red">{errorMessage(m.error)}</Alert>}
          <Field label="Name"><Input value={v.name} onChange={(e) => setV({ ...v, name: e.target.value })} /></Field>
          <Field label="Description"><Textarea rows={2} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} /></Field>
          <Checkbox label="Technical skill category" checked={v.is_technical} onChange={(e) => setV({ ...v, is_technical: e.target.checked })} />
        </div>
      </Dialog>
    </div>
  );
}
