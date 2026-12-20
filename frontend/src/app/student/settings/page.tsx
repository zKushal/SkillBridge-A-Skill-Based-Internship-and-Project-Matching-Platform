"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { OPPORTUNITY_TYPES, VISIBILITIES, WORK_ARRANGEMENTS } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Card, CardBody, CardHeader, PageHeader, Spinner } from "@/components/ui/misc";
import { ChangePasswordCard, DeactivateCard, NotificationPrefsCard, SessionsCard } from "@/components/common/account-settings";

type Vis = { visibility: string; show_resume_to_applied_orgs: boolean; searchable_by_providers: boolean };
type Pref = { opportunity_types: string[]; work_arrangements: string[]; preferred_locations: string[]; willing_to_relocate: boolean; expected_min_compensation: number | null; currency: string | null; career_objective: string | null; preferred_domains: string[]; available_from: string | null };

const VIS_TEXT: Record<string, string> = { public: "Visible to verified organizations and searchable", verified_orgs: "Visible to verified organizations", private: "Only organizations I apply to can see my profile" };

export default function Settings() {
  return (
    <div className="space-y-6">
      <PageHeader title="Settings" />
      <VisibilityCard />
      <PreferencesCard />
      <NotificationPrefsCard student />
      <ChangePasswordCard />
      <SessionsCard />
      <DeactivateCard />
    </div>
  );
}

function VisibilityCard() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["visibility"], queryFn: () => api.get<Vis>("/student-profiles/me/visibility") });
  const [v, setV] = React.useState<Vis | null>(null);
  React.useEffect(() => { if (q.data) setV(q.data); }, [q.data]);
  const m = useMutation({ mutationFn: () => api.put("/student-profiles/me/visibility", v), onSuccess: () => { toast.success("Privacy settings saved"); qc.invalidateQueries({ queryKey: ["visibility"] }); } });
  if (!v) return <Spinner />;
  return (
    <Card><CardHeader title="Profile visibility" /><CardBody className="space-y-4">
      <Field label="Who can see my profile" htmlFor="vis"><Select id="vis" value={v.visibility} onChange={(e) => setV({ ...v, visibility: e.target.value })}>{VISIBILITIES.map((x) => <option key={x} value={x}>{VIS_TEXT[x]}</option>)}</Select></Field>
      <Checkbox checked={v.searchable_by_providers} onChange={(e) => setV({ ...v, searchable_by_providers: e.target.checked })} label="Allow verified organizations to find me in candidate search" />
      <Checkbox checked={v.show_resume_to_applied_orgs} onChange={(e) => setV({ ...v, show_resume_to_applied_orgs: e.target.checked })} label="Let organizations I apply to download the resume I attach" />
      <div className="flex justify-end"><Button loading={m.isPending} onClick={() => m.mutate()}>Save</Button></div>
    </CardBody></Card>
  );
}

function PreferencesCard() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["preferences"], queryFn: () => api.get<Pref>("/student-profiles/me/preferences") });
  const [v, setV] = React.useState<Pref | null>(null);
  const [locs, setLocs] = React.useState("");
  const [domains, setDomains] = React.useState("");
  React.useEffect(() => { if (q.data) { setV(q.data); setLocs(q.data.preferred_locations.join(", ")); setDomains(q.data.preferred_domains.join(", ")); } }, [q.data]);
  const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
  const m = useMutation({
    mutationFn: () => api.put("/student-profiles/me/preferences", { ...v, preferred_locations: split(locs), preferred_domains: split(domains), currency: v?.currency || null, career_objective: v?.career_objective || null, available_from: v?.available_from || null }),
    onSuccess: () => { toast.success("Preferences saved; matches will be recalculated"); qc.invalidateQueries({ queryKey: ["preferences"] }); },
  });
  if (!v) return <Spinner />;
  const toggle = (k: "opportunity_types" | "work_arrangements", x: string) => setV({ ...v, [k]: v[k].includes(x) ? v[k].filter((y) => y !== x) : [...v[k], x] });
  return (
    <Card><CardHeader title="Opportunity preferences" description="Used for the location and preference part of your match score." /><CardBody className="space-y-4">
      <Field label="Opportunity types"><div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">{OPPORTUNITY_TYPES.map((t) => <Checkbox key={t} checked={v.opportunity_types.includes(t)} onChange={() => toggle("opportunity_types", t)} label={label(t)} />)}</div></Field>
      <Field label="Work arrangements"><div className="flex gap-4">{WORK_ARRANGEMENTS.map((t) => <Checkbox key={t} checked={v.work_arrangements.includes(t)} onChange={() => toggle("work_arrangements", t)} label={label(t)} />)}</div></Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Preferred locations" hint="Comma separated"><Input value={locs} onChange={(e) => setLocs(e.target.value)} /></Field>
        <Field label="Preferred domains" hint="Comma separated"><Input value={domains} onChange={(e) => setDomains(e.target.value)} /></Field>
        <Field label="Expected minimum pay"><Input type="number" min={0} step="any" value={v.expected_min_compensation ?? ""} onChange={(e) => { const nv=e.target.value; if(nv!=="" && Number(nv)<0) return; setV({ ...v, expected_min_compensation: nv ? Number(nv) : null }); }} onKeyDown={(e)=>{ if(["-","e","E","+"].includes(e.key)) e.preventDefault(); }} /></Field>
        <Field label="Currency"><Input maxLength={3} value={v.currency ?? ""} onChange={(e) => setV({ ...v, currency: e.target.value.toUpperCase() })} placeholder="NPR" /></Field>
        <Field label="Available from"><Input type="date" min={new Date().toISOString().slice(0,10)} value={v.available_from ?? ""} onChange={(e) => setV({ ...v, available_from: e.target.value })} /></Field>
      </div>
      <Checkbox checked={v.willing_to_relocate} onChange={(e) => setV({ ...v, willing_to_relocate: e.target.checked })} label="I am willing to relocate" />
      <Field label="Career objective"><Textarea rows={2} value={v.career_objective ?? ""} onChange={(e) => setV({ ...v, career_objective: e.target.value })} /></Field>
      <div className="flex justify-end"><Button loading={m.isPending} onClick={() => m.mutate()}>Save preferences</Button></div>
    </CardBody></Card>
  );
}
