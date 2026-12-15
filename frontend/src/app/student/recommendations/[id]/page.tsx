"use client";
import Link from "next/link";
import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { MatchExplanation, OpportunityFull } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { MatchBreakdown } from "@/components/opportunity/match-explanation";

export default function Explain({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const r = useQuery({ queryKey: ["explain", id], queryFn: () => api.get<MatchExplanation & { opportunity: OpportunityFull }>(`/matching/opportunities/${id}`) });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const m = r.data!;
  return (
    <div>
      <PageHeader title={m.opportunity.title} description={`${m.opportunity.organization.name} · why this matched`}
        actions={<><Button asChild variant="outline"><Link href={`/student/skill-gap?opportunity=${id}`}>Close the gap</Link></Button><Button asChild><Link href={`/opportunities/${id}`}>View & apply</Link></Button></>} />
      <MatchBreakdown m={m} />
    </div>
  );
}
