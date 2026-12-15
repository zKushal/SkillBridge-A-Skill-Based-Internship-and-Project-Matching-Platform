"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { api, type Paged } from "@/lib/api";
import type { Opportunity } from "@/lib/types";
import { OPPORTUNITY_TYPES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Checkbox, Select } from "@/components/ui/form";
import { Alert, EmptyState, ErrorState, PageHeader, Pagination, Spinner } from "@/components/ui/misc";
import { OpportunityCard } from "@/components/opportunity/opportunity-card";

export default function Recs() {
  const qc = useQueryClient();
  const [page, setPage] = React.useState(1);
  const [min, setMin] = React.useState("0");
  const [type, setType] = React.useState("");
  const [eligible, setEligible] = React.useState(false);
  const r = useQuery({ queryKey: ["recommendations", page, min, type, eligible], queryFn: () => api.get<Paged<Opportunity> & { notice: string }>("/recommendations", { page, page_size: 12, min_score: min, type, eligible_only: eligible || undefined }) });
  const refresh = useMutation({ mutationFn: () => api.post<{ computed?: number }>("/recommendations/refresh"), onSuccess: () => { toast.success("Matches recalculated"); qc.invalidateQueries({ queryKey: ["recommendations"] }); } });
  return (
    <div>
      <PageHeader title="Recommended for you" description="Ranked by eligibility, then compatibility score. Open any card to see why it matched."
        actions={<Button variant="outline" loading={refresh.isPending} onClick={() => refresh.mutate()}><RefreshCw /> Recalculate</Button>} />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Select className="w-44" value={min} onChange={(e) => { setMin(e.target.value); setPage(1); }} aria-label="Minimum score"><option value="0">Any score</option><option value="40">40%+</option><option value="60">60%+</option><option value="75">75%+</option></Select>
        <Select className="w-52" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }} aria-label="Type"><option value="">All types</option>{OPPORTUNITY_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}</Select>
        <Checkbox checked={eligible} onChange={(e) => { setEligible(e.target.checked); setPage(1); }} label="Only where I meet mandatory requirements" />
      </div>
      {r.data?.notice && <Alert tone="blue" className="mb-4">{r.data.notice}</Alert>}
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <><div className="grid gap-4 md:grid-cols-2">{r.data.items.map((o) => <OpportunityCard key={o.id} o={o} href={`/student/recommendations/${o.id}`} />)}</div>
          <Pagination page={page} pageSize={12} total={r.data.total} onPage={setPage} /></>
      ) : <EmptyState title="No recommendations yet" description="Add skills and preferences. Matches are computed when you update your profile and whenever an opportunity is published." />}
    </div>
  );
}
