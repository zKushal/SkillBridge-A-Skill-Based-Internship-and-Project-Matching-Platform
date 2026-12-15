"use client";
import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { DIFFICULTIES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Input, Select } from "@/components/ui/form";
import { EmptyState, ErrorState, Pagination, Spinner } from "@/components/ui/misc";
import { IdeaCard, type Idea } from "@/components/projects/project-components";

export default function Ideas() {
  const { data: me } = useMe();
  const [q, setQ] = React.useState("");
  const [difficulty, setDifficulty] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["ideas", q, difficulty, page], queryFn: () => api.get<Paged<Idea>>("/project-ideas", { q, difficulty, page, page_size: 12 }) });
  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <h1 className="text-2xl font-bold">Project ideas</h1>
      <p className="mt-1 text-sm text-slate-500">Curated, realistic project ideas to build portfolio evidence for your skills.</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Input className="max-w-sm" placeholder="Search ideas" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search ideas" />
        <Select className="w-48" value={difficulty} onChange={(e) => { setDifficulty(e.target.value); setPage(1); }} aria-label="Difficulty"><option value="">Any difficulty</option>{DIFFICULTIES.map((d) => <option key={d} value={d}>{label(d)}</option>)}</Select>
      </div>
      <div className="mt-6">
        {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
          <><div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{r.data.items.map((i) => <IdeaCard key={i.id} idea={i} canSave={!!me?.roles.includes("student")} />)}</div>
            <Pagination page={page} pageSize={12} total={r.data.total} onPage={setPage} /></>
        ) : <EmptyState title="No ideas match" />}
      </div>
    </div>
  );
}
