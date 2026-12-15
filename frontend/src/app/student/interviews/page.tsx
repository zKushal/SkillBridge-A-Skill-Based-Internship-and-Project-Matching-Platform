"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/form";
import { Card, CardBody, EmptyState, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { InterviewSummary, type InterviewView } from "@/components/common/interview-card";

export default function Interviews() {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["my-interviews"], queryFn: () => api.get<InterviewView[]>("/interviews/mine") });
  const [target, setTarget] = React.useState<{ id: string; response: string } | null>(null);
  const [note, setNote] = React.useState("");
  const m = useMutation({ mutationFn: () => api.post(`/interviews/mine/${target!.id}/respond`, { response: target!.response, note: note || null }), onSuccess: () => { toast.success("Response sent"); setTarget(null); setNote(""); qc.invalidateQueries({ queryKey: ["my-interviews"] }); } });
  const now = Date.now();
  const upcoming = r.data?.filter((i) => new Date(i.scheduled_at).getTime() >= now) || [];
  const past = r.data?.filter((i) => new Date(i.scheduled_at).getTime() < now) || [];
  const section = (title: string, list: InterviewView[]) => (
    <div className="space-y-3"><h2 className="font-semibold">{title}</h2>
      {list.length ? list.map((i) => <Card key={i.id}><CardBody><InterviewSummary i={i} actions={["scheduled", "reschedule_requested", "confirmed"].includes(i.status) && new Date(i.scheduled_at).getTime() >= now ? (
        <div className="flex flex-wrap gap-2">
          {i.status !== "confirmed" && <Button size="sm" onClick={() => setTarget({ id: i.id, response: "confirm" })}>Confirm</Button>}
          <Button size="sm" variant="outline" onClick={() => setTarget({ id: i.id, response: "reschedule" })}>Reschedule</Button>
          <Button size="sm" variant="ghost" onClick={() => setTarget({ id: i.id, response: "decline" })}>Decline</Button>
        </div>) : undefined} /></CardBody></Card>) : <EmptyState title={`No ${title.toLowerCase()} interviews`} />}
    </div>
  );
  return (
    <div className="space-y-6">
      <PageHeader title="Interviews" />
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : <>{section("Upcoming", upcoming)}{section("Past", past)}</>}
      <Dialog open={!!target} onOpenChange={(o) => !o && setTarget(null)} title={`Respond: ${target?.response}`} footer={<Button loading={m.isPending} onClick={() => m.mutate()}>Send</Button>}>
        <Field label="Note to the organization (optional)"><Textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder={target?.response === "reschedule" ? "Suggest times that work for you" : ""} /></Field>
      </Dialog>
    </div>
  );
}
