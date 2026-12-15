"use client";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { Opportunity } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { OpportunityCard } from "@/components/opportunity/opportunity-card";

type SavedSearch = { id: string; name: string; params: Record<string, string | string[]>; alert_enabled: boolean; created_at: string };

export default function Saved() {
  const qc = useQueryClient();
  const saved = useQuery({ queryKey: ["saved"], queryFn: () => api.get<Opportunity[] | { items: Opportunity[] }>("/opportunities/saved") });
  const searches = useQuery({ queryKey: ["saved-searches"], queryFn: () => api.get<SavedSearch[]>("/opportunity-search/saved-searches") });
  const delSearch = useMutation({ mutationFn: (id: string) => api.del(`/opportunity-search/saved-searches/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ["saved-searches"] }) });
  const items = Array.isArray(saved.data) ? saved.data : saved.data?.items || [];
  const toQs = (p: SavedSearch["params"]) => { const u = new URLSearchParams(); Object.entries(p).forEach(([k, v]) => (Array.isArray(v) ? v.forEach((x) => u.append(k, x)) : v && u.set(k, String(v)))); return u.toString(); };
  return (
    <div className="space-y-6">
      <PageHeader title="Saved" />
      <Card>
        <CardHeader title="Saved searches" description="You get alerts when new opportunities match a saved search with alerts on." />
        <CardBody>
          {searches.isLoading ? <Spinner /> : searches.data?.length ? (
            <ul className="divide-y divide-slate-100">{searches.data.map((s) => (
              <li key={s.id} className="flex items-center justify-between py-2 text-sm">
                <Link className="text-brand-700 hover:underline" href={`/opportunities?${toQs(s.params)}`}>{s.name}</Link>
                <span className="flex items-center gap-2 text-xs text-slate-500">{Object.entries(s.params).map(([k, v]) => `${label(k)}: ${Array.isArray(v) ? v.join("/") : v}`).join(" · ")} · {fmtDate(s.created_at)}
                  <Button size="icon" variant="ghost" aria-label="Delete saved search" onClick={() => delSearch.mutate(s.id)}><Trash2 /></Button></span>
              </li>))}</ul>
          ) : <EmptyState title="No saved searches" description="Use “Save search” on the search page." />}
        </CardBody>
      </Card>
      <h2 className="text-lg font-semibold">Saved opportunities</h2>
      {saved.isLoading ? <Spinner /> : saved.error ? <ErrorState error={saved.error} /> : items.length ? (
        <div className="grid gap-4 md:grid-cols-2">{items.map((o) => <OpportunityCard key={o.id} o={{ ...o, saved: true }} />)}</div>
      ) : <EmptyState title="Nothing saved yet" />}
    </div>
  );
}
