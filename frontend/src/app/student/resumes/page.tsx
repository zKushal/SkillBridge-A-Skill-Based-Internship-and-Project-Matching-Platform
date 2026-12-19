"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage, fileUrl } from "@/lib/api";
import { PROFICIENCIES } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, KV, PageHeader, Spinner, StatusBadge } from "@/components/ui/misc";

type Parsed = { skills: { skill_id: string; name: string; matched_text?: string; method?: string; confidence?: number; already_in_profile?: boolean }[]; education?: { level?: string; text?: string }[]; years_experience?: number | null; sections?: Record<string, string>; contact?: Record<string, string>; warnings?: string[] };
type Resume = { id: string; title: string; is_default: boolean; parse_status: string; parse_message: string | null; parsed_data: Parsed | null; parsed_at: string | null; created_at: string; file_id: string; file_name: string | null; size_bytes: number | null };

export default function ResumesPage() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["resumes"], queryFn: () => api.get<Resume[]>("/resumes"), refetchInterval: (q) => (q.state.data?.some((r) => r.parse_status === "queued" || r.parse_status === "processing") ? 2000 : false) });
  const [file, setFile] = React.useState<File>();
  const [title, setTitle] = React.useState("My CV");
  const [err, setErr] = React.useState<string | null>(null);
  const [del, setDel] = React.useState<Resume | null>(null);
  const inv = () => qc.invalidateQueries({ queryKey: ["resumes"] });
  const upload = useMutation({
    mutationFn: () => { const fd = new FormData(); fd.append("file", file!); fd.append("title", title); fd.append("parse", "true"); return api.post("/resumes", fd); },
    onSuccess: () => { toast.success("Uploaded. Extracting skills…"); setFile(undefined); inv(); },
    onError: (e) => setErr(errorMessage(e)),
  });
  const mk = useMutation({ mutationFn: (id: string) => api.post(`/resumes/${id}/default`), onSuccess: inv });
  const parse = useMutation({ mutationFn: (id: string) => api.post(`/resumes/${id}/parse`), onSuccess: inv });
  const remove = useMutation({ mutationFn: (id: string) => api.del(`/resumes/${id}`), onSuccess: () => { setDel(null); toast.success("Deleted"); inv(); } });
  return (
    <div className="space-y-6">
      <PageHeader title="Resumes" description="Upload PDF or DOCX (max 10 MB). We suggest skills from your CV; nothing is added to your profile until you approve it." />
      <Card>
        <CardHeader title="Upload a resume" />
        <CardBody>
          <form className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={(e) => { e.preventDefault(); setErr(null); if (file) upload.mutate(); }}>
            <Field label="Title" htmlFor="rt"><Input id="rt" value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
            <Field label="File" required htmlFor="rf"><Input id="rf" type="file" accept=".pdf,.docx" onChange={(e) => setFile(e.target.files?.[0])} /></Field>
            <Button type="submit" disabled={!file} loading={upload.isPending}>Upload</Button>
          </form>
          {err && <Alert tone="red" className="mt-3">{err}</Alert>}
        </CardBody>
      </Card>
      {list.isLoading ? <Spinner /> : list.error ? <ErrorState error={list.error} /> : list.data?.length ? list.data.map((r) => (
        <Card key={r.id}>
          <CardHeader title={<span className="flex items-center gap-2">{r.title}{r.is_default && <Badge tone="brand">default</Badge>}</span>}
            description={`${r.file_name || "file"} · ${r.size_bytes ? Math.round(r.size_bytes / 1024) + " KB" : ""} · uploaded ${fmtDate(r.created_at)}`}
            action={<div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" asChild><a href={fileUrl(r.file_id)} target="_blank" rel="noreferrer">Open</a></Button>
              {!r.is_default && <Button size="sm" variant="outline" onClick={() => mk.mutate(r.id)}>Make default</Button>}
              <Button size="sm" variant="outline" loading={parse.isPending && parse.variables === r.id} onClick={() => parse.mutate(r.id)}>Re-extract</Button>
              <Button size="sm" variant="destructive" onClick={() => setDel(r)}>Delete</Button>
            </div>} />
          <CardBody>
            <div className="mb-3 flex items-center gap-2 text-sm">Extraction: <StatusBadge status={r.parse_status} />{r.parse_message && <span className="text-slate-500">{r.parse_message}</span>}</div>
            {(r.parse_status === "done" || r.parse_status === "partial") && r.parsed_data && <ParsedView r={r} />}
          </CardBody>
        </Card>
      )) : <EmptyState title="No resumes uploaded" />}
      <ConfirmDialog open={!!del} onOpenChange={(o) => !o && setDel(null)} title="Delete this resume?" description="Applications that already used it keep their reference, but the file will no longer be downloadable." destructive confirmLabel="Delete" loading={remove.isPending} onConfirm={() => del && remove.mutate(del.id)} />
    </div>
  );
}

function ParsedView({ r }: { r: Resume }) {
  const qc = useQueryClient();
  const p = r.parsed_data!;
  const candidates = p.skills.filter((s) => !s.already_in_profile);
  const [sel, setSel] = React.useState<string[]>([]);
  const [prof, setProf] = React.useState("beginner");
  const approve = useMutation({
    mutationFn: () => api.post<{ added: string[]; skipped: string[] }>(`/resumes/${r.id}/approve-skills`, { skill_ids: sel, proficiency: prof }),
    onSuccess: (x) => { toast.success(`Added ${x.added.length} skill(s) to your profile`); setSel([]); qc.invalidateQueries({ queryKey: ["resumes"] }); qc.invalidateQueries({ queryKey: ["my-skills"] }); },
  });
  return (
    <div className="space-y-4">
      <Alert tone="blue">Extracted suggestions can be wrong. Review each one before adding it to your profile.</Alert>
      {!!p.warnings?.length && <Alert tone="amber">{p.warnings.join(" ")}</Alert>}
      <KV items={[["Detected education", p.education?.map((e) => label(e.level) || e.text).join(", ")], ["Detected experience", p.years_experience != null ? `${p.years_experience} years` : null]]} />
      <div>
        <h3 className="mb-2 text-sm font-semibold">Suggested skills ({p.skills.length})</h3>
        {p.skills.length ? (
          <div className="flex flex-wrap gap-3">{p.skills.map((s) => (
            <div key={s.skill_id} className="rounded-md border border-slate-200 px-2 py-1">
              {s.already_in_profile ? <span className="text-sm text-slate-400">{s.name} (already in profile)</span>
                : <Checkbox checked={sel.includes(s.skill_id)} onChange={(e) => setSel(e.target.checked ? [...sel, s.skill_id] : sel.filter((x) => x !== s.skill_id))} label={<span>{s.name}{s.matched_text && s.matched_text.toLowerCase() !== s.name.toLowerCase() ? <span className="text-xs text-slate-400"> (“{s.matched_text}”)</span> : null}</span>} />}
            </div>))}</div>
        ) : <p className="text-sm text-slate-500">No known skills were found in this file.</p>}
      </div>
      {!!candidates.length && (
        <div className="flex flex-wrap items-end gap-3">
          <Button size="sm" variant="outline" onClick={() => setSel(candidates.map((c) => c.skill_id))}>Select all</Button>
          <Field label="Proficiency for added skills" htmlFor={`p-${r.id}`}><Select id={`p-${r.id}`} className="w-40" value={prof} onChange={(e) => setProf(e.target.value)}>{PROFICIENCIES.map((x) => <option key={x} value={x}>{label(x)}</option>)}</Select></Field>
          <Button disabled={!sel.length} loading={approve.isPending} onClick={() => approve.mutate()}>Add {sel.length} selected</Button>
        </div>
      )}
    </div>
  );
}
