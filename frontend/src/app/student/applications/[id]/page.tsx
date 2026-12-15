"use client";
import * as React from "react";
import Link from "next/link";
import { use } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner, StatusBadge } from "@/components/ui/misc";
import { InterviewSummary, type InterviewView } from "@/components/common/interview-card";

type App = {
  id: string; status: string; submitted_at: string; updated_at: string; cover_letter: string | null; portfolio_url: string | null; resume_id: string | null;
  match_score_at_submission: number | null; answers: { question: string; answer: string }[]; history: { status: string; at: string }[];
  interviews: InterviewView[]; can_withdraw: boolean; rejection_reason: string | null;
  opportunity: { id: string; title: string; organization: { id: string; name: string }; opportunity_type: string; status: string };
};

export default function AppDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["application", id], queryFn: () => api.get<App>(`/applications/mine/${id}`) });
  const [open, setOpen] = React.useState(false);
  const [reason, setReason] = React.useState("");
  const w = useMutation({ mutationFn: () => api.post(`/applications/mine/${id}/withdraw`, { reason: reason || null }), onSuccess: () => { toast.success("Application withdrawn"); setOpen(false); qc.invalidateQueries({ queryKey: ["application", id] }); qc.invalidateQueries({ queryKey: ["applications"] }); } });
  const respond = useMutation({ mutationFn: (x: { iid: string; response: string }) => api.post(`/interviews/mine/${x.iid}/respond`, { response: x.response }), onSuccess: () => { toast.success("Response sent"); qc.invalidateQueries({ queryKey: ["application", id] }); } });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const a = r.data!;
  return (
    <div className="space-y-6">
      <PageHeader title={a.opportunity.title} description={`${a.opportunity.organization.name} · submitted ${fmtDate(a.submitted_at)}`}
        actions={<>
          <Button asChild variant="outline"><Link href={`/opportunities/${a.opportunity.id}`}>View opportunity</Link></Button>
          <Button asChild variant="outline"><Link href={`/student/messages?org=${a.opportunity.organization.id}`}>Message organization</Link></Button>
          {a.can_withdraw && <Button variant="destructive" onClick={() => setOpen(true)}>Withdraw</Button>}
        </>} />
      <div className="flex items-center gap-3">Current status: <StatusBadge status={a.status} /></div>
      {a.rejection_reason && <Alert tone="amber" title="Feedback from the organization">{a.rejection_reason}</Alert>}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Timeline" /><CardBody>
          <ol className="relative space-y-4 border-l border-slate-200 pl-5">{a.history.map((h, i) => (
            <li key={i}><span className="absolute -left-1.5 mt-1 h-3 w-3 rounded-full bg-brand-600" /><p className="text-sm font-medium">{label(h.status)}</p><p className="text-xs text-slate-500">{fmtDate(h.at, true)}</p></li>
          ))}</ol>
        </CardBody></Card>
        <Card><CardHeader title="Interviews" /><CardBody className="space-y-4">
          {a.interviews.length ? a.interviews.map((i) => (
            <InterviewSummary key={i.id} i={i} actions={["scheduled", "reschedule_requested"].includes(i.status) ? (
              <div className="flex gap-2">
                <Button size="sm" onClick={() => respond.mutate({ iid: i.id, response: "confirm" })}>Confirm</Button>
                <Button size="sm" variant="outline" onClick={() => respond.mutate({ iid: i.id, response: "reschedule" })}>Ask to reschedule</Button>
                <Button size="sm" variant="ghost" onClick={() => respond.mutate({ iid: i.id, response: "decline" })}>Decline</Button>
              </div>) : undefined} />
          )) : <p className="text-sm text-slate-500">No interviews scheduled.</p>}
        </CardBody></Card>
      </div>
      <Card><CardHeader title="What you submitted" /><CardBody className="space-y-3 text-sm">
        <p><span className="font-medium">Resume:</span> {a.resume_id ? "attached" : "none"}</p>
        {a.portfolio_url && <p><span className="font-medium">Portfolio:</span> <a className="text-brand-700 hover:underline" href={a.portfolio_url} target="_blank" rel="noopener noreferrer">{a.portfolio_url}</a></p>}
        {a.cover_letter && <div><p className="font-medium">Cover letter</p><p className="prose-text">{a.cover_letter}</p></div>}
        {a.answers.map((x) => <div key={x.question}><p className="font-medium">{x.question}</p><p className="prose-text">{x.answer}</p></div>)}
        {a.match_score_at_submission != null && <p className="text-xs text-slate-500">Compatibility at submission: {Math.round(a.match_score_at_submission)}% (advisory)</p>}
      </CardBody></Card>
      <ConfirmDialog open={open} onOpenChange={setOpen} title="Withdraw this application?" description="The organization will see that you withdrew. You can apply again later while the opportunity is open." destructive confirmLabel="Withdraw" loading={w.isPending} onConfirm={() => w.mutate()}>
        <Field label="Reason (optional)"><Textarea value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </ConfirmDialog>
    </div>
  );
}
