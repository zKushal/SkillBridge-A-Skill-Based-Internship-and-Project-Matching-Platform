"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api, type Paged } from "@/lib/api";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, EmptyState, ErrorState, PageHeader, Pagination, Spinner } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";
import { SkillAutocomplete } from "@/components/common/skill-autocomplete";

type Row = { student_id: string; full_name: string; headline: string | null; city: string | null; country: string | null; skills: { name: string; proficiency: string }[] };

export default function Page() {
  return (
    <div>
      <PageHeader title="Candidate search" description="Students who chose to be discoverable by verified organizations." />
      <WithOrg requireVerified>{(orgId) => <Inner orgId={orgId} />}</WithOrg>
    </div>
  );
}

function Inner({ orgId }: { orgId: string }) {
  const [skills, setSkills] = React.useState<string[]>([]);
  const [draft, setDraft] = React.useState("");
  const [q, setQ] = React.useState("");
  const [loc, setLoc] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["candidates", orgId, skills, q, loc, page], queryFn: () => api.get<Paged<Row>>(`/organizations/${orgId}/candidates`, { skill: skills, q, location: loc, page, page_size: 20 }) });
  return (
    <div className="space-y-4">
      <Alert tone="blue">Search results are not ranked by suitability. Only skills, headline and location are used; protected characteristics are never collected for search.</Alert>
      <div className="grid gap-2 md:grid-cols-3">
        <SkillAutocomplete value={draft} onChange={setDraft} onPick={(s) => { if (s && !skills.includes(s)) setSkills([...skills, s]); setDraft(""); setPage(1); }} placeholder="Require a skill (pick from list)" />
        <Input placeholder="Name or headline" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Name or headline" />
        <Input placeholder="City or country" value={loc} onChange={(e) => { setLoc(e.target.value); setPage(1); }} aria-label="Location" />
      </div>
      {skills.length > 0 && <div className="flex flex-wrap gap-2">{skills.map((s) => <Badge key={s} tone="blue">{s}<button className="ml-1" aria-label={`Remove ${s}`} onClick={() => setSkills(skills.filter((x) => x !== s))}><X className="h-3 w-3" /></button></Badge>)}</div>}
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <div className="grid gap-3 md:grid-cols-2">{r.data.items.map((c) => (
          <Card key={c.student_id}><CardBody>
            <div className="flex items-start justify-between gap-2">
              <div><Link href={`/provider/candidates/${c.student_id}`} className="font-semibold text-brand-700 hover:underline">{c.full_name}</Link>
                <p className="text-sm text-slate-600">{c.headline || "No headline"}</p>
                <p className="text-xs text-slate-500">{[c.city, c.country].filter(Boolean).join(", ")}</p></div>
              <Button size="sm" variant="outline" asChild><Link href={`/provider/messages?student=${c.student_id}`}>Message</Link></Button>
            </div>
            <div className="mt-2 flex flex-wrap gap-1">{c.skills.slice(0, 12).map((s) => <Badge key={s.name}>{s.name} · {label(s.proficiency)}</Badge>)}</div>
          </CardBody></Card>))}
        </div>
      ) : <EmptyState title="No candidates found" description="Try fewer skills or a broader location." />}
      {r.data && <Pagination page={page} pageSize={20} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
