"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { api, qs, API_BASE, type Paged } from "@/lib/api";
import { APPLICATION_STATUSES } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Pagination, ScoreBadge, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";

type Row = { id: string; status: string; submitted_at: string; student: { id: string; full_name: string }; opportunity: { id: string; title: string }; match_score: number | null; is_eligible: boolean | null; matched_skills: string[]; missing_skills: string[] };

export default function Page() { return <Suspense fallback={<Spinner />}><div><PageHeader title="Applications" /><WithOrg requireVerified>{(orgId) => <Inner orgId={orgId} />}</WithOrg></div></Suspense>; }

function Inner({ orgId }: { orgId: string }) {
  const sp = useSearchParams();
  const [opp, setOpp] = React.useState(sp.get("opportunity_id") || "");
  const [status, setStatus] = React.useState("");
  const [q, setQ] = React.useState("");
  const [skill, setSkill] = React.useState("");
  const [minScore, setMinScore] = React.useState("");
  const [sort, setSort] = React.useState("newest");
  const [page, setPage] = React.useState(1);
  const opps = useQuery({ queryKey: ["org-opps", orgId, "all"], queryFn: () => api.get<Paged<{ id: string; title: string }>>(`/organizations/${orgId}/opportunities`, { page_size: 100 }) });
  const r = useQuery({ queryKey: ["org-apps", orgId, opp, status, q, skill, minScore, sort, page], queryFn: () => api.get<Paged<Row>>(`/organizations/${orgId}/applications`, { opportunity_id: opp, status, q, skill, min_score: minScore, sort, page, page_size: 25 }) });
  const reset = () => setPage(1);
  return (
    <div>
      <div className="mb-4 grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
        <Select value={opp} onChange={(e) => { setOpp(e.target.value); reset(); }} aria-label="Opportunity"><option value="">All opportunities</option>{opps.data?.items.map((o) => <option key={o.id} value={o.id}>{o.title}</option>)}</Select>
        <Select value={status} onChange={(e) => { setStatus(e.target.value); reset(); }} aria-label="Status"><option value="">All statuses</option>{APPLICATION_STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
        <Input placeholder="Name or email" value={q} onChange={(e) => { setQ(e.target.value); reset(); }} aria-label="Search" />
        <Input placeholder="Has skill" value={skill} onChange={(e) => { setSkill(e.target.value); reset(); }} aria-label="Skill" />
        <Select value={minScore} onChange={(e) => { setMinScore(e.target.value); reset(); }} aria-label="Minimum score"><option value="">Any score</option>{["40", "60", "75"].map((x) => <option key={x} value={x}>{x}%+</option>)}</Select>
        <Select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort"><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="score">Highest score</option></Select>
      </div>
      <div className="mb-3 flex justify-end"><Button variant="outline" size="sm" asChild><a href={`${API_BASE}/organizations/${orgId}/applications/export${qs({ opportunity_id: opp })}`}><Download /> Export CSV</a></Button></div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Candidate</Th><Th>Opportunity</Th><Th>Score</Th><Th>Matched / missing</Th><Th>Submitted</Th><Th>Status</Th></tr></thead><tbody>{r.data.items.map((a) => (
          <tr key={a.id}><Td><Link className="font-medium text-brand-700 hover:underline" href={`/provider/applications/${a.id}`}>{a.student.full_name}</Link></Td><Td>{a.opportunity.title}</Td>
            <Td><ScoreBadge score={a.match_score} eligible={a.is_eligible} /></Td>
            <Td className="text-xs"><span className="text-emerald-700">{a.matched_skills.slice(0, 4).join(", ") || "—"}</span><br /><span className="text-red-600">{a.missing_skills.slice(0, 4).join(", ")}</span></Td>
            <Td>{fmtDate(a.submitted_at)}</Td><Td><StatusBadge status={a.status} /></Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No applications match" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
