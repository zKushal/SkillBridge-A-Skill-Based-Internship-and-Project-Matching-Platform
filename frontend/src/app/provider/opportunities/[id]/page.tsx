"use client";
import * as React from "react";
import Link from "next/link";
import { use } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";
import { api, errorMessage, fileUrl, type Paged } from "@/lib/api";
import type { OpportunityFull } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Pagination, ScoreBadge, Spinner, StatCard, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { WithOrg } from "@/components/common/org-guard";
import { OpportunityForm } from "@/components/provider/opportunity-form";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <WithOrg requireVerified>{(orgId, role, verified) => <Detail orgId={orgId} id={id} canManage={role !== "read_only"} verified={verified} />}</WithOrg>;
}

const ACTIONS: Record<string, { action: string; label: string; variant?: "outline" | "destructive" }[]> = {
  draft: [{ action: "publish", label: "Publish" }], rejected: [{ action: "publish", label: "Resubmit" }],
  published: [{ action: "pause", label: "Pause", variant: "outline" }, { action: "close", label: "Close", variant: "destructive" }],
  paused: [{ action: "reopen", label: "Reopen" }, { action: "close", label: "Close", variant: "destructive" }],
  closed: [{ action: "reopen", label: "Reopen" }], expired: [{ action: "reopen", label: "Reopen (set a new deadline first)" }], pending_review: [],
};

function Detail({ orgId, id, canManage, verified }: { orgId: string; id: string; canManage: boolean; verified: boolean }) {
  const qc = useQueryClient();
  const router = useRouter();
  const base = `/organizations/${orgId}/opportunities/${id}`;
  const q = useQuery({ queryKey: ["org-opp", id], queryFn: () => api.get<OpportunityFull>(base) });
  const [confirm, setConfirm] = React.useState<string | null>(null);
  const inv = () => { qc.invalidateQueries({ queryKey: ["org-opp", id] }); qc.invalidateQueries({ queryKey: ["org-opps"] }); };
  const act = useMutation({ mutationFn: (a: string) => api.post<OpportunityFull>(`${base}/${a}`), onSuccess: (o, a) => { toast.success(a === "publish" && o.status === "pending_review" ? "Submitted for moderation" : `Done: ${a}`); setConfirm(null); inv(); }, onError: (e) => { toast.error(errorMessage(e)); setConfirm(null); } });
  const dup = useMutation({ mutationFn: () => api.post<OpportunityFull>(`${base}/duplicate`), onSuccess: (o) => { toast.success("Duplicated as draft"); router.push(`/provider/opportunities/${o.id}`); } });
  const del = useMutation({ mutationFn: () => api.del(base), onSuccess: () => { toast.success("Draft deleted"); qc.invalidateQueries({ queryKey: ["org-opps"] }); router.push("/provider/opportunities"); } });
  if (q.isLoading) return <Spinner />;
  if (q.error) return <ErrorState error={q.error} />;
  const o = q.data!;
  return (
    <div>
      <PageHeader title={o.title} description={<span className="flex items-center gap-2">{label(o.opportunity_type)} <StatusBadge status={o.status} /> {o.requirements_version ? <span className="text-xs">requirements v{o.requirements_version}</span> : null}</span>}
        actions={canManage && <>
          {(ACTIONS[o.status] || []).map((a) => <Button key={a.action} variant={a.variant} disabled={a.action === "publish" && !verified} title={a.action === "publish" && !verified ? "Your organization must be verified first" : undefined} loading={act.isPending && act.variables === a.action} onClick={() => (a.action === "close" ? setConfirm("close") : act.mutate(a.action))}>{a.label}</Button>)}
          <Button variant="outline" loading={dup.isPending} onClick={() => dup.mutate()}>Duplicate</Button>
          {o.status === "draft" && <Button variant="ghost" onClick={() => setConfirm("delete")}>Delete draft</Button>}
          {["published", "closed", "expired"].includes(o.status) && <Button asChild variant="ghost"><Link href={`/opportunities/${o.id}`} target="_blank">Public page</Link></Button>}
        </>} />
      {o.status === "draft" && !verified && <Alert tone="amber" className="mb-4">Publishing requires a verified organization. <Link className="underline" href="/provider/verification">Verification status</Link></Alert>}
      {o.moderation_note && <Alert tone="amber" className="mb-4" title="Moderator note">{o.moderation_note}</Alert>}
      <Tabs defaultValue="candidates">
        <TabsList>
          <TabsTrigger value="candidates">Matching candidates</TabsTrigger>
          <TabsTrigger value="stats">Statistics</TabsTrigger>
          {canManage && <TabsTrigger value="edit">Edit</TabsTrigger>}
          {canManage && <TabsTrigger value="media">Images & attachments</TabsTrigger>}
        </TabsList>
        <TabsContent value="candidates"><Candidates orgId={orgId} id={id} /></TabsContent>
        <TabsContent value="stats"><Stats base={base} id={id} /></TabsContent>
        {canManage && <TabsContent value="edit">
          {o.status === "published" && <Alert tone="blue" className="mb-4">Changing skills or eligibility on a published listing recalculates matches. Students are notified once per requirements version.</Alert>}
          <OpportunityForm orgId={orgId} initial={o} onSaved={() => inv()} />
        </TabsContent>}
        {canManage && <TabsContent value="media"><Media base={base} o={o} onChange={inv} /></TabsContent>}
      </Tabs>
      <ConfirmDialog open={confirm === "close"} onOpenChange={(x) => !x && setConfirm(null)} title="Close this opportunity?" description="It stops accepting applications. Existing applications are kept." destructive confirmLabel="Close" loading={act.isPending} onConfirm={() => act.mutate("close")} />
      <ConfirmDialog open={confirm === "delete"} onOpenChange={(x) => !x && setConfirm(null)} title="Delete this draft?" destructive confirmLabel="Delete" loading={del.isPending} onConfirm={() => del.mutate()} />
    </div>
  );
}

type Cand = { student_id: string; full_name: string; headline: string | null; city: string | null; score: number; is_eligible: boolean; matched_skills: string[]; missing_skills: string[]; partial_matches: string[]; has_applied: boolean };

function Candidates({ orgId, id }: { orgId: string; id: string }) {
  const [min, setMin] = React.useState("40");
  const [eligible, setEligible] = React.useState(false);
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["opp-candidates", id, min, eligible, page], queryFn: () => api.get<Paged<Cand> & { hidden_by_privacy: number; notice: string }>(`/organizations/${orgId}/opportunities/${id}/matching-candidates`, { min_score: min, eligible_only: eligible || undefined, page, page_size: 20 }) });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Select className="w-40" value={min} onChange={(e) => { setMin(e.target.value); setPage(1); }} aria-label="Minimum score">{["0", "40", "60", "75"].map((x) => <option key={x} value={x}>{x}%+</option>)}</Select>
        <Checkbox checked={eligible} onChange={(e) => setEligible(e.target.checked)} label="Meets all mandatory requirements" />
      </div>
      {r.data?.notice && <Alert tone="blue">{r.data.notice}{r.data.hidden_by_privacy ? ` ${r.data.hidden_by_privacy} matching student(s) are hidden by their privacy settings.` : ""}</Alert>}
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Candidate</Th><Th>Score</Th><Th>Matched</Th><Th>Partial</Th><Th>Missing</Th><Th>Applied</Th></tr></thead><tbody>{r.data.items.map((c) => (
          <tr key={c.student_id}><Td><Link className="font-medium text-brand-700 hover:underline" href={`/provider/candidates/${c.student_id}?opportunity=${id}`}>{c.full_name}</Link><div className="text-xs text-slate-500">{c.headline}{c.city ? ` · ${c.city}` : ""}</div></Td>
            <Td><ScoreBadge score={c.score} eligible={c.is_eligible} /></Td>
            <Td className="text-xs">{c.matched_skills.join(", ") || "—"}</Td><Td className="text-xs">{c.partial_matches.join(", ") || "—"}</Td><Td className="text-xs">{c.missing_skills.join(", ") || "—"}</Td>
            <Td>{c.has_applied ? <Badge tone="green">applied</Badge> : <Badge>not yet</Badge>}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No matching candidates at this threshold" />}
      {r.data && <Pagination page={page} pageSize={20} total={r.data.total} onPage={setPage} />}
    </div>
  );
}

function Stats({ base, id }: { base: string; id: string }) {
  const r = useQuery({ queryKey: ["opp-stats", id], queryFn: () => api.get<{ views: number; applications: number; applications_by_status: Record<string, number>; conversion_rate: number | null; views_over_time: { date: string; views: number }[]; matched_candidates: number; average_match_score: number | null; strong_matches: number }>(`${base}/statistics`) });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const d = r.data!;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Views" value={d.views} /><StatCard label="Applications" value={d.applications} /><StatCard label="Conversion" value={d.conversion_rate != null ? `${d.conversion_rate}%` : "—"} />
        <StatCard label="Matched students" value={d.matched_candidates} /><StatCard label="Strong matches (≥60%)" value={d.strong_matches} hint={d.average_match_score != null ? `average ${d.average_match_score}%` : undefined} />
      </div>
      <Card><CardHeader title="Applications by status" /><CardBody className="flex flex-wrap gap-2">{Object.keys(d.applications_by_status).length ? Object.entries(d.applications_by_status).map(([k, v]) => <Badge key={k}>{label(k)}: {v}</Badge>) : <span className="text-sm text-slate-500">No applications yet</span>}</CardBody></Card>
      <Card><CardHeader title="Views per day" /><CardBody className="h-56">{d.views_over_time.length ? <ResponsiveContainer><BarChart data={d.views_over_time}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" fontSize={11} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><Bar dataKey="views" fill="#1d5ef1" /></BarChart></ResponsiveContainer> : <EmptyState title="No views yet" />}</CardBody></Card>
    </div>
  );
}

function Media({ base, o, onChange }: { base: string; o: OpportunityFull; onChange: () => void }) {
  const [title, setTitle] = React.useState("");
  const [file, setFile] = React.useState<File>();
  const up = useMutation({ mutationFn: (x: { f: File; kind: string }) => { const fd = new FormData(); fd.append("file", x.f); fd.append("kind", x.kind); return api.post(`${base}/banner`, fd); }, onSuccess: () => { toast.success("Uploaded"); onChange(); } });
  const rm = useMutation({ mutationFn: (fid: string) => api.del(`${base}/images/${fid}`), onSuccess: onChange });
  const att = useMutation({ mutationFn: () => { const fd = new FormData(); fd.append("file", file!); fd.append("title", title); return api.post(`${base}/attachments`, fd); }, onSuccess: () => { toast.success("Attachment added"); setTitle(""); setFile(undefined); onChange(); } });
  const rmAtt = useMutation({ mutationFn: (aid: string) => api.del(`${base}/attachments/${aid}`), onSuccess: onChange });
  const pick = (kind: string) => (e: React.ChangeEvent<HTMLInputElement>) => { const f = e.target.files?.[0]; if (f) up.mutate({ f, kind }); e.target.value = ""; };
  return (
    <div className="space-y-6">
      <Card><CardHeader title="Banner" /><CardBody className="space-y-3">
        {o.banner_url ? <div className="flex items-start gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={o.banner_url} alt="Banner" className="h-32 rounded-md object-cover" />{o.banner_file_id && <Button size="sm" variant="ghost" onClick={() => rm.mutate(o.banner_file_id!)}>Remove</Button>}</div> : <p className="text-sm text-slate-500">No banner.</p>}
        <Input type="file" accept=".jpg,.jpeg,.png,.webp" onChange={pick("banner")} aria-label="Upload banner" className="max-w-sm" />
      </CardBody></Card>
      <Card><CardHeader title="Additional images (max 8)" /><CardBody className="space-y-3">
        <div className="flex flex-wrap gap-3">{o.image_file_ids.map((f) => <div key={f} className="relative">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={fileUrl(f, { thumb: true })} alt="" className="h-24 w-24 rounded-md object-cover" /><Button size="sm" variant="ghost" onClick={() => rm.mutate(f)}>Remove</Button></div>)}</div>
        <Input type="file" accept=".jpg,.jpeg,.png,.webp" onChange={pick("image")} aria-label="Upload image" className="max-w-sm" />
      </CardBody></Card>
      <Card><CardHeader title="Attachments" description="Public once the opportunity is published (PDF, DOCX)." /><CardBody className="space-y-3">
        {o.attachments?.length ? <ul className="space-y-1 text-sm">{o.attachments.map((a) => <li key={a.id} className="flex items-center gap-3"><a className="text-brand-700 hover:underline" href={a.url} target="_blank" rel="noreferrer">{a.title}</a><span className="text-xs text-slate-400">{a.file_name}</span><Button size="sm" variant="ghost" onClick={() => rmAtt.mutate(a.id)}>Remove</Button></li>)}</ul> : <p className="text-sm text-slate-500">No attachments.</p>}
        <form className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={(e) => { e.preventDefault(); if (file && title) att.mutate(); }}>
          <Field label="Title" required><Input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
          <Field label="File" required><Input type="file" accept=".pdf,.docx" onChange={(e) => setFile(e.target.files?.[0])} /></Field>
          <Button type="submit" disabled={!file || !title} loading={att.isPending}>Add</Button>
        </form>
      </CardBody></Card>
      <p className="text-xs text-slate-400">Last updated {fmtDate(o.updated_at, true)}</p>
    </div>
  );
}
