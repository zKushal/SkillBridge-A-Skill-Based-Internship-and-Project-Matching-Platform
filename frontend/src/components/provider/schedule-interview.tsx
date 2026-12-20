"use client";
import * as React from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { INTERVIEW_TYPES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";

function safeTz() {
  const fallback = "UTC";
  try {
    const tz = typeof Intl !== "undefined" ? Intl.DateTimeFormat().resolvedOptions().timeZone : fallback;
    if (!tz) return fallback;
    // validate IANA zone in this runtime; backend also validates
    new Intl.DateTimeFormat("en-US", { timeZone: tz }).format(new Date());
    return tz;
  } catch {
    return fallback;
  }
}

export function ScheduleInterview({ open, onOpenChange, orgId, applicationId, onDone }: { open: boolean; onOpenChange: (o: boolean) => void; orgId: string; applicationId: string; onDone: () => void }) {
  const tz = safeTz();
  const [v, setV] = React.useState({ title: "Interview", interview_type: "online", scheduled_at: "", duration_minutes: "45", meeting_link: "", location: "", candidate_instructions: "", internal_notes: "" });
  const [err, setErr] = React.useState<string | null>(null);
  const m = useMutation({
    mutationFn: () => {
      const dt = new Date(v.scheduled_at);
      if (Number.isNaN(dt.getTime())) throw new Error("Please enter a valid interview date and time.");
      if (dt <= new Date()) throw new Error("Interview time must be in the future.");
      return api.post(`/interviews/organizations/${orgId}`, { application_id: applicationId, title: v.title, interview_type: v.interview_type, scheduled_at: dt.toISOString(), duration_minutes: Number(v.duration_minutes), timezone: safeTz(), meeting_link: v.meeting_link || null, location: v.location || null, candidate_instructions: v.candidate_instructions || null, internal_notes: v.internal_notes || null });
    },
    onSuccess: () => { toast.success("Interview scheduled; the candidate was emailed"); onOpenChange(false); onDone(); },
    onError: (e) => setErr(errorMessage(e)),
  });
  const set = (k: string, x: string) => setV({ ...v, [k]: x });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Schedule interview" wide footer={<Button loading={m.isPending} disabled={!v.scheduled_at} onClick={() => { setErr(null); m.mutate(); }}>Schedule</Button>}>
      <div className="grid gap-4 sm:grid-cols-2">
        {err && <Alert tone="red" className="sm:col-span-2">{err}</Alert>}
        <Field label="Title"><Input value={v.title} onChange={(e) => set("title", e.target.value)} /></Field>
        <Field label="Type"><Select value={v.interview_type} onChange={(e) => set("interview_type", e.target.value)}>{INTERVIEW_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}</Select></Field>
        <Field label={`Date and time (${tz})`}><Input type="datetime-local" min={new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0,16)} value={v.scheduled_at} onChange={(e) => set("scheduled_at", e.target.value)} /></Field>
        <Field label="Duration (minutes)"><Input type="number" min={10} max={480} step={5} value={v.duration_minutes} onChange={(e) => { const nv=e.target.value; if(nv!=="" && Number(nv)<0) return; set("duration_minutes", nv); }} onKeyDown={(e)=>{ if(["-","e","E","+"].includes(e.key)) e.preventDefault(); }} /></Field>
        {v.interview_type === "online" && <Field label="Meeting link" className="sm:col-span-2"><Input type="url" value={v.meeting_link} onChange={(e) => set("meeting_link", e.target.value)} placeholder="https://" /></Field>}
        {v.interview_type === "in_person" && <Field label="Location" className="sm:col-span-2"><Input value={v.location} onChange={(e) => set("location", e.target.value)} /></Field>}
        <Field label="Instructions for the candidate" className="sm:col-span-2"><Textarea rows={2} value={v.candidate_instructions} onChange={(e) => set("candidate_instructions", e.target.value)} /></Field>
        <Field label="Internal notes (not shared)" className="sm:col-span-2"><Textarea rows={2} value={v.internal_notes} onChange={(e) => set("internal_notes", e.target.value)} /></Field>
      </div>
    </Dialog>
  );
}
