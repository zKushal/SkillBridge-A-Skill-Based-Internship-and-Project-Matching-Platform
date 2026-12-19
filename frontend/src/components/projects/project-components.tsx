"use client";
import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { BadgeCheck, Users } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { COMPENSATIONS, DIFFICULTIES, PROJECT_KINDS, WORK_ARRANGEMENTS } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, KV, Spinner, StatusBadge } from "@/components/ui/misc";
import { ReportButton } from "@/components/common/report-button";

export type Project = {
  id: string; kind: string; title: string; description: string; problem_statement: string | null; skills: { id: string; name: string }[];
  tech_stack: string[]; difficulty: string; duration: string | null; max_contributors: number; compensation: string; compensation_details: string | null;
  work_arrangement: string; location: string | null; mentor_details: string | null; application_deadline: string | null; status: string;
  image_url: string | null; organization: { id: string; name: string; is_verified: boolean } | null; owner: { id: string; full_name: string } | null;
  category_id: string | null; member_count: number; created_at: string; pending_applications?: number;
  members?: { user_id: string; full_name: string; role: string; contribution_status: string | null }[]; can_manage?: boolean;
  my_application?: { id: string; status: string } | null; saved?: boolean; is_member?: boolean; files?: { id: string; url: string }[];
};

export function ProjectCard({ p, base = "/projects" }: { p: Project; base?: string }) {
  return (
    <Card className="flex flex-col p-4">
      <div className="flex items-start justify-between gap-2">
        <Link href={`${base}/${p.id}`} className="font-semibold text-slate-900 hover:text-brand-700">{p.title}</Link>
        <StatusBadge status={p.status} />
      </div>
      <p className="mt-1 text-xs text-slate-500">
        {p.organization ? <span className="inline-flex items-center gap-1">{p.organization.name}{p.organization.is_verified && <BadgeCheck className="h-3.5 w-3.5 text-brand-600" />}</span> : `Student-led by ${p.owner?.full_name || "a student"}`}
        {" · "}{label(p.kind)} · {label(p.difficulty)}
      </p>
      <p className="mt-2 line-clamp-3 text-sm text-slate-600">{p.description}</p>
      <div className="mt-3 flex flex-wrap gap-1">{p.skills.slice(0, 6).map((s) => <Badge key={s.id} tone="brand">{s.name}</Badge>)}</div>
      <div className="mt-3 flex items-center gap-3 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1"><Users className="h-3.5 w-3.5" />{p.member_count}/{p.max_contributors + 1} members</span>
        {p.pending_applications ? <Badge tone="amber">{p.pending_applications} pending requests</Badge> : null}
      </div>
    </Card>
  );
}

export function ProjectForm({ initial, organizationId, onSaved }: { initial?: Project; organizationId?: string; onSaved: (p: Project) => void }) {
  const [v, setV] = React.useState({
    kind: initial?.kind || (organizationId ? "software" : "student_team"), title: initial?.title || "", description: initial?.description || "",
    problem_statement: initial?.problem_statement || "", skills: initial?.skills.map((s) => s.name).join(", ") || "", tech_stack: initial?.tech_stack.join(", ") || "",
    difficulty: initial?.difficulty || "intermediate", duration: initial?.duration || "", max_contributors: initial?.max_contributors || 4,
    compensation: initial?.compensation || "unpaid", compensation_details: initial?.compensation_details || "", work_arrangement: initial?.work_arrangement || "remote",
    location: initial?.location || "", mentor_details: initial?.mentor_details || "", application_deadline: initial?.application_deadline?.slice(0, 10) || "",
    status: initial?.status || "open",
  });
  const [err, setErr] = React.useState<string | null>(null);
  const set = (k: string, x: unknown) => setV((s) => ({ ...s, [k]: x }));
  const m = useMutation({
    mutationFn: () => {
      const body = {
        ...v, organization_id: organizationId || null, problem_statement: v.problem_statement || null, duration: v.duration || null,
        compensation_details: v.compensation_details || null, location: v.location || null, mentor_details: v.mentor_details || null,
        application_deadline: v.application_deadline ? new Date(v.application_deadline + "T23:59:00").toISOString() : null,
        skills: v.skills.split(",").map((s) => s.trim()).filter(Boolean), tech_stack: v.tech_stack.split(",").map((s) => s.trim()).filter(Boolean),
        max_contributors: Number(v.max_contributors),
      };
      return initial ? api.put<Project>(`/project-opportunities/${initial.id}`, body) : api.post<Project>("/project-opportunities", body);
    },
    onSuccess: (p) => { toast.success("Project saved"); onSaved(p); },
    onError: (e) => setErr(errorMessage(e)),
  });
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setErr(null); m.mutate(); }}>
      {err && <Alert tone="red">{err}</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Title" required><Input value={v.title} onChange={(e) => set("title", e.target.value)} required minLength={3} /></Field>
        <Field label="Kind" required><Select value={v.kind} onChange={(e) => set("kind", e.target.value)}>{PROJECT_KINDS.map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select></Field>
      </div>
      <Field label="Description" required hint="At least 20 characters"><Textarea value={v.description} onChange={(e) => set("description", e.target.value)} required minLength={20} /></Field>
      <Field label="Problem statement"><Textarea rows={2} value={v.problem_statement} onChange={(e) => set("problem_statement", e.target.value)} /></Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Required skills" hint="Comma separated"><Input value={v.skills} onChange={(e) => set("skills", e.target.value)} placeholder="React, Python" /></Field>
        <Field label="Tech stack" hint="Comma separated"><Input value={v.tech_stack} onChange={(e) => set("tech_stack", e.target.value)} placeholder="Next.js, FastAPI" /></Field>
        <Field label="Difficulty" required><Select value={v.difficulty} onChange={(e) => set("difficulty", e.target.value)}>{DIFFICULTIES.map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select></Field>
        <Field label="Contributors needed"><Input type="number" min={1} max={100} value={v.max_contributors} onChange={(e) => set("max_contributors", e.target.value)} /></Field>
        <Field label="Duration"><Input value={v.duration} onChange={(e) => set("duration", e.target.value)} placeholder="3 months" /></Field>
        <Field label="Application deadline"><Input type="date" value={v.application_deadline} onChange={(e) => set("application_deadline", e.target.value)} /></Field>
        <Field label="Compensation"><Select value={v.compensation} onChange={(e) => set("compensation", e.target.value)}>{COMPENSATIONS.map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select></Field>
        <Field label="Compensation details"><Input value={v.compensation_details} onChange={(e) => set("compensation_details", e.target.value)} /></Field>
        <Field label="Work arrangement"><Select value={v.work_arrangement} onChange={(e) => set("work_arrangement", e.target.value)}>{WORK_ARRANGEMENTS.map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select></Field>
        <Field label="Location"><Input value={v.location} onChange={(e) => set("location", e.target.value)} /></Field>
        <Field label="Status"><Select value={v.status} onChange={(e) => set("status", e.target.value)}>{["draft", "open", "in_progress", "completed", "closed"].map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select></Field>
      </div>
      <Field label="Mentor details"><Textarea rows={2} value={v.mentor_details} onChange={(e) => set("mentor_details", e.target.value)} /></Field>
      <div className="flex justify-end"><Button type="submit" loading={m.isPending}>{initial ? "Save changes" : "Create project"}</Button></div>
    </form>
  );
}

type JoinReq = { id: string; user_id: string; full_name: string; motivation: string; status: string; created_at: string };

export function ProjectDetail({ id }: { id: string }) {
  const { data: me } = useMe();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["project", id], queryFn: () => api.get<Project>(`/project-opportunities/${id}`) });
  const p = q.data;
  const reqs = useQuery({ queryKey: ["project-reqs", id], queryFn: () => api.get<JoinReq[]>(`/project-opportunities/${id}/applications`), enabled: !!p?.can_manage });
  const [joinOpen, setJoinOpen] = React.useState(false);
  const [editOpen, setEditOpen] = React.useState(false);
  const [motivation, setMotivation] = React.useState("");
  const refresh = () => { qc.invalidateQueries({ queryKey: ["project", id] }); qc.invalidateQueries({ queryKey: ["project-reqs", id] }); qc.invalidateQueries({ queryKey: ["projects"] }); };
  const join = useMutation({ mutationFn: () => api.post(`/project-opportunities/${id}/apply`, { motivation }), onSuccess: () => { toast.success("Request sent"); setJoinOpen(false); refresh(); } });
  const decide = useMutation({ mutationFn: (x: { app: string; decision: string }) => api.post(`/project-opportunities/${id}/applications/${x.app}`, { decision: x.decision }), onSuccess: () => { toast.success("Updated"); refresh(); } });
  const save = useMutation({ mutationFn: () => (p?.saved ? api.del(`/project-opportunities/${id}/save`) : api.post(`/project-opportunities/${id}/save`)), onSuccess: refresh });
  const remove = useMutation({ mutationFn: (uid: string) => api.del(`/project-opportunities/${id}/members/${uid}`), onSuccess: () => { toast.success("Member removed"); refresh(); } });
  const upload = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append("file", f); fd.append("kind", "file"); return api.post(`/project-opportunities/${id}/files`, fd); },
    onSuccess: () => { toast.success("File uploaded"); refresh(); },
  });
  if (q.isLoading) return <Spinner />;
  if (q.error) return <ErrorState error={q.error} />;
  if (!p) return null;
  const canJoin = !!me && !p.is_member && !p.can_manage && p.status === "open" && (!p.my_application || p.my_application.status === "rejected");
  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold">{p.title}</h1>
            <p className="mt-1 text-sm text-slate-500">{p.organization ? p.organization.name : `Student-led by ${p.owner?.full_name}`} · {label(p.kind)}</p>
            <div className="mt-2 flex gap-2"><StatusBadge status={p.status} /><Badge>{label(p.difficulty)}</Badge></div>
          </div>
          <div className="flex flex-wrap gap-2">
            {me && <Button variant="outline" onClick={() => save.mutate()} loading={save.isPending}>{p.saved ? "Saved" : "Save"}</Button>}
            {canJoin && <Button onClick={() => setJoinOpen(true)}>Request to join</Button>}
            {p.my_application && !p.is_member && <Badge tone="amber">Your request: {label(p.my_application.status)}</Badge>}
            {p.can_manage && <Button variant="outline" onClick={() => setEditOpen(true)}>Edit</Button>}
            {!me && <Button asChild><Link href={`/login?next=/projects/${p.id}`}>Log in to join</Link></Button>}
            {me && !p.can_manage && <ReportButton targetType="project" targetId={p.id} />}
          </div>
        </div>
        <p className="prose-text mt-4">{p.description}</p>
        {p.problem_statement && <><h3 className="mt-4 font-semibold">Problem</h3><p className="prose-text">{p.problem_statement}</p></>}
        <div className="mt-4"><KV items={[
          ["Skills", p.skills.map((s) => s.name).join(", ")], ["Tech stack", p.tech_stack.join(", ")], ["Duration", p.duration],
          ["Contributors", `${p.max_contributors} wanted`], ["Compensation", label(p.compensation) + (p.compensation_details ? ` — ${p.compensation_details}` : "")],
          ["Work", label(p.work_arrangement) + (p.location ? ` · ${p.location}` : "")], ["Deadline", p.application_deadline ? fmtDate(p.application_deadline) : null], ["Mentor", p.mentor_details],
        ]} /></div>
      </Card>
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader title="Team" />
          <CardBody>
            <ul className="space-y-2">{p.members?.map((m) => (
              <li key={m.user_id} className="flex items-center justify-between text-sm">
                <span>{m.full_name} <span className="text-xs text-slate-500">({m.role})</span></span>
                {p.can_manage && m.role !== "owner" && <Button size="sm" variant="ghost" onClick={() => remove.mutate(m.user_id)}>Remove</Button>}
              </li>))}</ul>
          </CardBody>
        </Card>
        {(p.is_member || p.can_manage) && (
          <Card>
            <CardHeader title="Shared files" description="Visible to team members only" action={p.can_manage ? <label className="cursor-pointer text-sm font-medium text-brand-700"><input type="file" className="hidden" accept=".pdf,.docx,.png,.jpg,.jpeg" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />Upload</label> : undefined} />
            <CardBody>{p.files?.length ? <ul className="space-y-1 text-sm">{p.files.map((f, i) => <li key={f.id}><a className="text-brand-700 hover:underline" href={f.url} target="_blank" rel="noreferrer">File {i + 1}</a></li>)}</ul> : <p className="text-sm text-slate-500">No files yet.</p>}</CardBody>
          </Card>
        )}
      </div>
      {p.can_manage && (
        <Card>
          <CardHeader title="Join requests" />
          <CardBody>
            {reqs.isLoading ? <Spinner /> : reqs.data?.length ? (
              <ul className="divide-y divide-slate-100">{reqs.data.map((r) => (
                <li key={r.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
                  <div><p className="font-medium">{r.full_name} <StatusBadge status={r.status} /></p><p className="text-sm text-slate-600">{r.motivation}</p><p className="text-xs text-slate-400">{fmtDate(r.created_at)}</p></div>
                  {r.status === "pending" && <div className="flex gap-2">
                    <Button size="sm" onClick={() => decide.mutate({ app: r.id, decision: "accept" })}>Accept</Button>
                    <Button size="sm" variant="outline" onClick={() => decide.mutate({ app: r.id, decision: "reject" })}>Reject</Button>
                  </div>}
                </li>))}</ul>
            ) : <EmptyState title="No requests yet" />}
          </CardBody>
        </Card>
      )}
      <Dialog open={joinOpen} onOpenChange={setJoinOpen} title="Request to join" footer={<Button loading={join.isPending} disabled={motivation.trim().length < 10} onClick={() => join.mutate()}>Send request</Button>}>
        <Field label="Why do you want to join? What can you contribute?" required hint="At least 10 characters"><Textarea value={motivation} onChange={(e) => setMotivation(e.target.value)} /></Field>
      </Dialog>
      <Dialog open={editOpen} onOpenChange={setEditOpen} title="Edit project" wide>
        <ProjectForm initial={p} organizationId={p.organization?.id} onSaved={() => { setEditOpen(false); refresh(); }} />
      </Dialog>
    </div>
  );
}

export type Idea = {
  id: string; title: string; problem_statement: string; description: string; domain: string; difficulty: string; technologies: string[];
  required_skills: string[]; objectives: string[]; modules: string[]; development_steps: string[]; expected_outcome: string; skills_learned: string[];
  career_objectives?: string[]; source?: string; saved?: boolean; saved_status?: string | null;
  personalization?: { uses_your_skills: string[]; new_skills: string[]; relevance: number; llm?: boolean };
};

export function IdeaCard({ idea, canSave }: { idea: Idea; canSave?: boolean }) {
  const qc = useQueryClient();
  const [open, setOpen] = React.useState(false);
  const save = useMutation({
    mutationFn: () => (idea.saved ? api.del(`/project-ideas/${idea.id}/save`) : api.post(`/project-ideas/${idea.id}/save`)),
    onSuccess: () => { toast.success(idea.saved ? "Removed" : "Saved to your ideas"); qc.invalidateQueries({ queryKey: ["ideas"] }); qc.invalidateQueries({ queryKey: ["saved-ideas"] }); },
  });
  const status = useMutation({
    mutationFn: (s: string) => api.patch(`/project-ideas/${idea.id}/save`, { status: s }),
    onSuccess: () => { toast.success("Status updated"); qc.invalidateQueries({ queryKey: ["saved-ideas"] }); },
  });
  return (
    <Card className="flex flex-col p-4">
      <div className="flex items-start justify-between gap-2">
        <button className="text-left font-semibold text-slate-900 hover:text-brand-700" onClick={() => setOpen(true)}>{idea.title}</button>
        <Badge>{label(idea.difficulty)}</Badge>
      </div>
      <p className="mt-1 text-xs text-slate-500">{label(idea.domain)}</p>
      <p className="mt-2 line-clamp-3 text-sm text-slate-600">{idea.problem_statement}</p>
      <div className="mt-2 flex flex-wrap gap-1">{idea.technologies.slice(0, 5).map((t) => <Badge key={t} tone="brand">{t}</Badge>)}</div>
      {idea.personalization && (
        <p className="mt-2 text-xs text-slate-500">
          {idea.personalization.uses_your_skills.length ? `Uses your: ${idea.personalization.uses_your_skills.join(", ")}. ` : ""}
          {idea.personalization.new_skills.length ? `You will learn: ${idea.personalization.new_skills.slice(0, 4).join(", ")}.` : ""}
        </p>
      )}
      <div className="mt-auto flex flex-wrap gap-2 pt-3">
        <Button size="sm" variant="outline" onClick={() => setOpen(true)}>Details</Button>
        {canSave && <Button size="sm" variant={idea.saved ? "secondary" : "default"} loading={save.isPending} onClick={() => save.mutate()}>{idea.saved ? "Unsave" : "Save"}</Button>}
        {canSave && idea.saved && (
          <Select className="h-8 w-36 text-xs" value={idea.saved_status || "saved"} onChange={(e) => status.mutate(e.target.value)} aria-label="Progress">
            <option value="saved">Saved</option><option value="in_progress">In progress</option><option value="completed">Completed</option>
          </Select>
        )}
      </div>
      <Dialog open={open} onOpenChange={setOpen} title={idea.title} description={`${label(idea.difficulty)} · ${label(idea.domain)}`} wide>
        <div className="space-y-4 text-sm">
          <div><h4 className="font-semibold">Problem</h4><p className="text-slate-700">{idea.problem_statement}</p></div>
          <div><h4 className="font-semibold">Description</h4><p className="text-slate-700">{idea.description}</p></div>
          <List title="Objectives" items={idea.objectives} /><List title="Modules" items={idea.modules} />
          <List title="Development steps" items={idea.development_steps} ordered />
          <KV items={[["Technologies", idea.technologies.join(", ")], ["Required skills", idea.required_skills.join(", ")], ["Skills you will learn", idea.skills_learned.join(", ")], ["Expected outcome", idea.expected_outcome]]} />
        </div>
      </Dialog>
    </Card>
  );
}

function List({ title, items, ordered }: { title: string; items: string[]; ordered?: boolean }) {
  if (!items?.length) return null;
  const L = ordered ? "ol" : "ul";
  return <div><h4 className="font-semibold">{title}</h4><L className={`${ordered ? "list-decimal" : "list-disc"} space-y-0.5 pl-5 text-slate-700`}>{items.map((x) => <li key={x}>{x}</li>)}</L></div>;
}
