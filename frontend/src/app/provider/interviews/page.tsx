"use client";
import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Textarea } from "@/components/ui/form";
import { Alert, Card, CardBody, EmptyState, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";
import { InterviewSummary, type InterviewView } from "@/components/common/interview-card";

export default function Page() {
  return <div><PageHeader title="Interviews" description="Times are shown in your browser's timezone; each interview also lists the timezone it was scheduled in." /><WithOrg requireVerified>{(orgId) => <Inner orgId={orgId} />}</WithOrg></div>;
}

function Inner({ orgId }: { orgId: string }) {
  const qc = useQueryClient();
  const [upcoming, setUpcoming] = React.useState(true);
  const [edit, setEdit] = React.useState<InterviewView | null>(null);
  const r = useQuery({ queryKey: ["org-interviews", orgId, upcoming], queryFn: () => api.get<InterviewView[]>(`/interviews/organizations/${orgId}`, { upcoming }) });
  const patch = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) => api.patch(`/interviews/organizations/${orgId}/${id}`, body),
    onSuccess: () => { toast.success("Interview updated"); qc.invalidateQueries({ queryKey: ["org-interviews", orgId] }); setEdit(null); },
  });
  return (
    <div className="space-y-4">
      <Checkbox label="Upcoming only" checked={upcoming} onChange={(e) => setUpcoming(e.target.checked)} />
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? r.data.map((i) => (
        <Card key={i.id}><CardBody>
          <InterviewSummary i={i} actions={
            <div className="flex flex-wrap gap-2">
              {i.application_id && <Button size="sm" variant="ghost" asChild><Link href={`/provider/applications/${i.application_id}`}>Application</Link></Button>}
              {!["completed", "cancelled"].includes(i.status) && <>
                <Button size="sm" variant="outline" onClick={() => setEdit(i)}>Edit / reschedule</Button>
                <Button size="sm" variant="outline" loading={patch.isPending} onClick={() => patch.mutate({ id: i.id, body: { status: "completed" } })}>Mark completed</Button>
                <Button size="sm" variant="destructive" loading={patch.isPending} onClick={() => patch.mutate({ id: i.id, body: { status: "cancelled" } })}>Cancel</Button>
              </>}
            </div>} />
        </CardBody></Card>
      )) : <EmptyState title="No interviews" description="Schedule interviews from an application's page." />}
      {edit && <EditInterview i={edit} onClose={() => setEdit(null)} onSave={(body) => patch.mutate({ id: edit.id, body })} saving={patch.isPending} error={patch.error ? errorMessage(patch.error) : null} />}
    </div>
  );
}

function toLocalInput(iso: string) {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function EditInterview({ i, onClose, onSave, saving, error }: { i: InterviewView; onClose: () => void; onSave: (b: Record<string, unknown>) => void; saving: boolean; error: string | null }) {
  const [v, setV] = React.useState({ title: i.title, when: toLocalInput(i.scheduled_at), duration: String(i.duration_minutes), link: i.meeting_link || "", location: i.location || "", instr: i.candidate_instructions || "", notes: i.internal_notes || "" });
  const set = (k: keyof typeof v, x: string) => setV({ ...v, [k]: x });
  const save = () => {
    const body: Record<string, unknown> = { title: v.title, duration_minutes: Number(v.duration), location: v.location || null, candidate_instructions: v.instr || null, internal_notes: v.notes || null, meeting_link: v.link || null };
    const when = new Date(v.when).toISOString();
    if (new Date(when).getTime() !== new Date(i.scheduled_at).getTime()) body.scheduled_at = when;
    onSave(body);
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title="Edit interview" wide footer={<Button loading={saving} onClick={save}>Save</Button>}>
      <div className="grid gap-4 sm:grid-cols-2">
        {error && <Alert tone="red" className="sm:col-span-2">{error}</Alert>}
        <Field label="Title" required><Input value={v.title} onChange={(e) => set("title", e.target.value)} /></Field>
        <Field label="Date and time (your timezone)" required hint="Changing it notifies the candidate."><Input type="datetime-local" value={v.when} onChange={(e) => set("when", e.target.value)} /></Field>
        <Field label="Duration (minutes)"><Input type="number" min={10} max={480} value={v.duration} onChange={(e) => set("duration", e.target.value)} /></Field>
        <Field label="Meeting link"><Input type="url" value={v.link} onChange={(e) => set("link", e.target.value)} /></Field>
        <Field label="Location" className="sm:col-span-2"><Input value={v.location} onChange={(e) => set("location", e.target.value)} /></Field>
        <Field label="Instructions for the candidate" className="sm:col-span-2"><Textarea rows={2} value={v.instr} onChange={(e) => set("instr", e.target.value)} /></Field>
        <Field label="Internal notes" className="sm:col-span-2"><Textarea rows={2} value={v.notes} onChange={(e) => set("notes", e.target.value)} /></Field>
      </div>
    </Dialog>
  );
}
