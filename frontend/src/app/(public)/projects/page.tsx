"use client";
import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { DIFFICULTIES, PROJECT_KINDS } from "@/lib/types";
import { label } from "@/lib/utils";
import { Input, Select } from "@/components/ui/form";
import { EmptyState, ErrorState, Pagination, Spinner } from "@/components/ui/misc";
import { ProjectCard, type Project } from "@/components/projects/project-components";

export default function Projects() {
  const [q, setQ] = React.useState("");
  const [skill, setSkill] = React.useState("");
  const [kind, setKind] = React.useState("");
  const [difficulty, setDifficulty] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["projects", q, skill, kind, difficulty, page], queryFn: () => api.get<Paged<Project>>("/project-opportunities", { q, skill, kind, difficulty, page, page_size: 12 }) });
  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <h1 className="text-2xl font-bold">Collaborative projects</h1>
      <p className="mt-1 text-sm text-slate-500">Join student teams, open-source work, research and hackathons.</p>
      <div className="mt-4 grid gap-2 sm:grid-cols-4">
        <Input placeholder="Search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search projects" />
        <Input placeholder="Skill (e.g. React)" value={skill} onChange={(e) => { setSkill(e.target.value); setPage(1); }} aria-label="Skill" />
        <Select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Kind"><option value="">Any kind</option>{PROJECT_KINDS.map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select>
        <Select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} aria-label="Difficulty"><option value="">Any difficulty</option>{DIFFICULTIES.map((k) => <option key={k} value={k}>{label(k)}</option>)}</Select>
      </div>
      <div className="mt-6">
        {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
          <><div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{r.data.items.map((p) => <ProjectCard key={p.id} p={p} />)}</div>
            <Pagination page={page} pageSize={12} total={r.data.total} onPage={setPage} /></>
        ) : <EmptyState title="No open projects found" />}
      </div>
    </div>
  );
}
