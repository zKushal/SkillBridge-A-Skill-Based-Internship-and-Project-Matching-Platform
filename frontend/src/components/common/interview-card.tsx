"use client";
import * as React from "react";
import { CalendarDays, Clock, Link as LinkIcon, MapPin } from "lucide-react";
import { fmtDate, label } from "@/lib/utils";
import { Badge, StatusBadge } from "@/components/ui/misc";

export type InterviewView = {
  id: string; title: string; interview_type: string; scheduled_at: string; duration_minutes: number; timezone: string; meeting_link: string | null;
  location: string | null; candidate_instructions: string | null; status: string; student_response_note: string | null;
  organization?: string; opportunity_title?: string; student_name?: string | null; internal_notes?: string | null; application_id?: string;
};

export function InterviewSummary({ i, actions }: { i: InterviewView; actions?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="space-y-1 text-sm">
        <p className="font-semibold text-slate-900">{i.title} <StatusBadge status={i.status} /></p>
        {(i.opportunity_title || i.organization || i.student_name) && <p className="text-slate-500">{[i.student_name, i.opportunity_title, i.organization].filter(Boolean).join(" · ")}</p>}
        <p className="flex flex-wrap gap-x-4 gap-y-1 text-slate-600">
          <span className="inline-flex items-center gap-1"><CalendarDays className="h-4 w-4" />{fmtDate(i.scheduled_at, true)}</span>
          <span className="inline-flex items-center gap-1"><Clock className="h-4 w-4" />{i.duration_minutes} min · {i.timezone}</span>
          <Badge>{label(i.interview_type)}</Badge>
        </p>
        {i.meeting_link && <p><a href={i.meeting_link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-brand-700 hover:underline"><LinkIcon className="h-4 w-4" />Join meeting</a></p>}
        {i.location && <p className="inline-flex items-center gap-1 text-slate-600"><MapPin className="h-4 w-4" />{i.location}</p>}
        {i.candidate_instructions && <p className="text-slate-600">{i.candidate_instructions}</p>}
        {i.student_response_note && <p className="text-xs text-slate-500">Candidate note: {i.student_response_note}</p>}
        {i.internal_notes && <p className="text-xs text-amber-700">Internal: {i.internal_notes}</p>}
      </div>
      {actions}
    </div>
  );
}
