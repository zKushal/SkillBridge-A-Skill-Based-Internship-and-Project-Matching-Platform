"use client";
import * as React from "react";
import Link from "next/link";
import { use } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import type { MatchExplanation } from "@/lib/types";
import { INTERVIEW_TYPES } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner, StatusBadge } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { WithOrg } from "@/components/common/org-guard";
import { InterviewSummary, type InterviewView } from "@/components/common/interview-card";
import { MatchBreakdown } from "@/components/opportunity/match-explanation";
import { CandidateProfileView, type CandidateProfile } from "@/components/provider/candidate-profile";
import { ScheduleInterview } from "@/components/provider/schedule-interview";

type Detail = {
  id: string; status: string; submitted_at: string; student: { id: string; full_name: string }; opportunity: { id: string; title: string };
  match_score: number | null; is_eligible: boolean | null; cover_letter: string | null; portfolio_url: string | null; answers: { question: string; answer: string }[];
  resume: { id: string; title: string; file_name: string; download_url: string } | null; student_profile: CandidateProfile | null; match: MatchExplanation | null;
  notes: { id: string; note: string; author: string | null; created_at: string }[]; history: { from: string | null; to: string; note: string | null; at: string }[];
  interviews: InterviewView[]; allowed_transitions: string[];
};

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <WithOrg requireVerified>{(orgId, role) => <AppDetail orgId={orgId} id={id} canManage={role !== "read_only"} />}</WithOrg>;
}

function AppDetail({ orgId, id, canManage }: { orgId: string; id: string; canManage: boolean }) {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["org-app", id], queryFn: () => api.get<Detail>(`/organizations/${orgId}/applications/${id}`) });
  const inv = () => { qc.invalidateQueries({ queryKey: ["org-app", id] }); qc.invalidateQueries({ queryKey: ["org-apps"] }); };
  const [target, setTarget] = React.useState<string | null>(null);
  const [note, setNote] = React.useState("");
  const [reason, setReason] = React.useState("");
  const [newNote, setNewNote] = React.useState("");
  const [ivOpen, setIvOpen] = React.useState(false);
  const status = useMutation({ mutationFn: () => api.post(`/application-status/${orgId}/${id}`, { status: target, note: note || null, rejection_reason: target === "rejected" ? reason || null : null }), onSuccess: () => { toast.success("Status updated; the candidate was notified"); setTarget(null); setNote(""); setReason(""); inv(); } });
  const addNote = useMutation({ mutationFn: () => api.post(`/organizations/${orgId}/applications/${id}/notes`, { note: newNote }), onSuccess: () => { setNewNote(""); inv(); } });
  const delNote = useMutation({ mutationFn: (nid: string) => api.del(`/organizations/${orgId}/applications/${id}/notes/${nid}`), onSuccess: inv });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const a = r.data!;
  return (
    <div className="space-y-6">
      <PageHeader title={a.student.full_name} description={<>Applied to <Link className="text-brand-700 hover:underline" href={`/provider/opportunities/${a.opportunity.id}`}>{a.opportunity.title}</Link> on {fmtDate(a.submitted_at)}</>}
        actions={<>
          {a.resume && <Button asChild variant="outline"><a href={a.resume.download_url} target="_blank" rel="noreferrer">Resume: {a.resume.file_name}</a></Button>}
          {canManage && <Button variant="outline" asChild><Link href={`/provider/messages?student=${a.student.id}`}>Message</Link></Button>}
          {canManage && <Button onClick={() => setIvOpen(true)}>Schedule interview</Button>}
        </>} />
      <Card><CardBody className="flex flex-wrap items-center gap-3">
        <span className="text-sm">Status:</span> <StatusBadge status={a.status} />
        {canManage && a.allowed_transitions.filter((s) => s !== "interview_scheduled").map((s) => <Button key={s} size="sm" variant={s === "rejected" ? "destructive" : s === "archived" ? "ghost" : "outline"} onClick={() => setTarget(s)}>{label(s)}</Button>)}
      </CardBody></Card>
      <Tabs defaultValue="overview">
        <TabsList><TabsTrigger value="overview">Application</TabsTrigger><TabsTrigger value="match">Match breakdown</TabsTrigger><TabsTrigger value="profile">Profile</TabsTrigger></TabsList>
        <TabsContent value="overview">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card><CardHeader title="Submission" /><CardBody className="space-y-3 text-sm">
              {a.portfolio_url && <p><b>Portfolio:</b> <a className="text-brand-700 hover:underline" href={a.portfolio_url} target="_blank" rel="noopener noreferrer nofollow">{a.portfolio_url}</a></p>}
              {a.cover_letter ? <div><b>Cover letter</b><p className="prose-text">{a.cover_letter}</p></div> : <p className="text-slate-500">No cover letter.</p>}
              {a.answers.map((x) => <div key={x.question}><b>{x.question}</b><p className="prose-text">{x.answer}</p></div>)}
              {!a.resume && <p className="text-xs text-slate-500">No resume shared (none attached, or the candidate did not consent to sharing).</p>}
            </CardBody></Card>
            <div className="space-y-6">
              <Card><CardHeader title="Private notes" description="Visible to your organization only, never to the candidate." /><CardBody className="space-y-3">
                {a.notes.map((n) => <div key={n.id} className="flex items-start justify-between gap-2 rounded-md bg-amber-50 p-2 text-sm"><div><p className="whitespace-pre-line">{n.note}</p><p className="text-xs text-slate-500">{n.author} · {fmtDate(n.created_at, true)}</p></div>{canManage && <Button size="icon" variant="ghost" aria-label="Delete note" onClick={() => delNote.mutate(n.id)}><Trash2 /></Button>}</div>)}
                {canManage && <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (newNote.trim()) addNote.mutate(); }}><Textarea rows={2} value={newNote} onChange={(e) => setNewNote(e.target.value)} placeholder="Add a note" aria-label="New note" /><Button type="submit" loading={addNote.isPending}>Add</Button></form>}
              </CardBody></Card>
              <Card><CardHeader title="Interviews" /><CardBody className="space-y-4">{a.interviews.length ? a.interviews.map((i) => <InterviewSummary key={i.id} i={i} />) : <p className="text-sm text-slate-500">None scheduled.</p>}</CardBody></Card>
              <Card><CardHeader title="History" /><CardBody><ul className="space-y-1 text-sm">{a.history.map((h, i) => <li key={i}><span className="text-slate-500">{fmtDate(h.at, true)}</span> · {h.from ? `${label(h.from)} → ` : ""}{label(h.to)}{h.note ? ` — ${h.note}` : ""}</li>)}</ul></CardBody></Card>
            </div>
          </div>
        </TabsContent>
        <TabsContent value="match">{a.match ? <MatchBreakdown m={a.match} audience="provider" /> : <Alert>No match calculation available.</Alert>}</TabsContent>
        <TabsContent value="profile">{a.student_profile ? <CandidateProfileView p={a.student_profile} /> : <Alert>Profile not available.</Alert>}</TabsContent>
      </Tabs>
      <Dialog open={!!target} onOpenChange={(o) => !o && setTarget(null)} title={`Change status to ${label(target || "")}`} description="The candidate is notified by email and in the app (except archive)."
        footer={<Button variant={target === "rejected" ? "destructive" : "default"} loading={status.isPending} onClick={() => status.mutate()}>Confirm</Button>}>
        <div className="space-y-4">
          {status.error && <Alert tone="red">{errorMessage(status.error)}</Alert>}
          {target === "rejected" && <Field label="Feedback shared with the candidate (optional)" hint="Be respectful and specific; avoid anything about personal characteristics."><Textarea value={reason} onChange={(e) => setReason(e.target.value)} /></Field>}
          <Field label="Internal note for the history (optional)"><Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        </div>
      </Dialog>
      <ScheduleInterview open={ivOpen} onOpenChange={setIvOpen} orgId={orgId} applicationId={id} onDone={inv} />
    </div>
  );
}
