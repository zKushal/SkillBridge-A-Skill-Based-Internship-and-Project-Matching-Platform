"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Field, Select } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, EmptyState, PageHeader, Progress, Spinner } from "@/components/ui/misc";
import { toast } from "sonner";

type Gap = {
  target: string; coverage: number; acquired: { skill: string; proficiency: string; kind: string }[];
  partial: { skill: string; via: string | null; strength: number; kind: string; note: string }[];
  missing: { skill: string; skill_id: string; kind: string; weight: number; demand: number }[];
  priorities: { skill: string; priority: string; reason: string }[]; recommended_projects: { id: string; title: string; difficulty: string; covers: string[] }[]; notice: string;
};
type Step = { order: number; skill: string; priority: string; prerequisites: { skill: string; status: string }[]; practice_tasks: string[]; mini_project: string; expected_outcome: string; estimated_weeks?: number; resources?: string[] };
type Roadmap = { gap: Gap; roadmap: { steps: Step[]; notice?: string; total_weeks?: number } };

export default function Page() { return <Suspense fallback={<Spinner />}><SkillGap /></Suspense>; }

function SkillGap() {
  const sp = useSearchParams();
  const oppParam = sp.get("opportunity");
  const paths = useQuery({ queryKey: ["career-paths"], queryFn: () => api.get<{ key: string; title: string; skills: string[] }[]>("/skill-gap/career-paths") });
  const saved = useQuery({ queryKey: ["saved"], queryFn: () => api.get<{ id: string; title: string }[]>("/opportunities/saved") });
  const [mode, setMode] = React.useState(oppParam ? "opportunity" : "career");
  const [career, setCareer] = React.useState("backend-developer");
  const [opp, setOpp] = React.useState(oppParam || "");
  const m = useMutation({ mutationFn: () => api.post<Roadmap>("/skill-gap/roadmap", mode === "career" ? { career_path: career } : { opportunity_ids: [opp] }) });
  React.useEffect(() => { if (oppParam) m.mutate(); }, [oppParam]); // eslint-disable-line react-hooks/exhaustive-deps
  const d = m.data;
  return (
    <div className="space-y-6">
      <PageHeader title="Skill gap & learning roadmap" description="Compare your skills with a career path or an opportunity and get an ordered plan." />
      <Card><CardBody>
        <form className="grid items-end gap-3 sm:grid-cols-[180px_1fr_auto]" onSubmit={(e) => { e.preventDefault(); m.mutate(); }}>
          <Field label="Compare with" htmlFor="mode"><Select id="mode" value={mode} onChange={(e) => setMode(e.target.value)}><option value="career">Career path</option><option value="opportunity">Opportunity</option></Select></Field>
          {mode === "career" ? (
            <Field label="Career path" htmlFor="cp"><Select id="cp" value={career} onChange={(e) => setCareer(e.target.value)}>{paths.data?.map((p) => <option key={p.key} value={p.key}>{p.title}</option>)}</Select></Field>
          ) : (
            <Field label="Opportunity" htmlFor="op" hint="Choose from your saved opportunities, or use “Close the gap” on a recommendation"><Select id="op" value={opp} onChange={(e) => setOpp(e.target.value)}>
              <option value="">Choose…</option>{oppParam && !saved.data?.some((s) => s.id === oppParam) && <option value={oppParam}>Selected opportunity</option>}
              {saved.data?.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}</Select></Field>
          )}
          <Button type="submit" loading={m.isPending} disabled={mode === "opportunity" && !opp}>Analyse</Button>
        </form>
      </CardBody></Card>
      {m.error && <Alert tone="red">{errorMessage(m.error)}</Alert>}
      {m.isPending && <Spinner label="Analysing…" />}
      {d && (
        <>
          <Alert tone="blue">{d.gap.notice}</Alert>
          <Card><CardHeader title={`Target: ${d.gap.target}`} description={`You currently cover ${d.gap.coverage}% of the target skills.`} /><CardBody className="space-y-5">
            <Progress value={d.gap.coverage} />
            <div className="grid gap-4 md:grid-cols-3">
              <div><h3 className="mb-2 text-sm font-semibold text-emerald-700">You have ({d.gap.acquired.length})</h3><div className="flex flex-wrap gap-1">{d.gap.acquired.map((s) => <Badge key={s.skill} tone="green">{s.skill}</Badge>)}</div></div>
              <div><h3 className="mb-2 text-sm font-semibold text-amber-700">Partially covered ({d.gap.partial.length})</h3><ul className="space-y-1 text-xs text-slate-600">{d.gap.partial.map((s) => <li key={s.skill}><Badge tone="amber">{s.skill}</Badge> {s.note}</li>)}</ul></div>
              <div><h3 className="mb-2 text-sm font-semibold text-red-700">To learn ({d.gap.missing.length})</h3><ul className="space-y-1 text-sm">{d.gap.priorities.map((p) => <li key={p.skill} className="flex items-center gap-2"><Badge tone={p.priority === "high" ? "red" : p.priority === "medium" ? "amber" : "gray"}>{p.priority}</Badge>{p.skill}</li>)}</ul></div>
            </div>
          </CardBody></Card>
          <Card><CardHeader title="Learning roadmap" description="Prerequisites come first. Add evidence (a project or certificate) for each skill as you learn it." /><CardBody>
            {d.roadmap.steps.length ? <ol className="space-y-4">{d.roadmap.steps.map((s) => (
              <li key={s.skill} className="rounded-md border border-slate-200 p-4">
                <div className="flex flex-wrap items-center gap-2"><span className="flex h-6 w-6 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white">{s.order}</span><span className="font-semibold">{s.skill}</span><Badge>{s.priority} priority</Badge>{s.estimated_weeks ? <span className="text-xs text-slate-500">~{s.estimated_weeks} weeks</span> : null}</div>
                {!!s.prerequisites.length && <p className="mt-2 text-xs text-slate-500">Prerequisites: {s.prerequisites.map((p) => `${p.skill} (${p.status})`).join(", ")}</p>}
                <ul className="mt-2 list-disc pl-5 text-sm text-slate-700">{s.practice_tasks.map((t) => <li key={t}>{t}</li>)}<li>Mini project: {s.mini_project}</li></ul>
                <p className="mt-1 text-xs text-slate-500">{s.expected_outcome}</p>
              </li>))}</ol> : <EmptyState title="Nothing to learn for this target" description="You already cover all listed skills." />}
          </CardBody></Card>
          {!!d.gap.recommended_projects.length && <div><h2 className="mb-3 font-semibold">Projects that build these skills</h2><div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">{d.gap.recommended_projects.map((i) => <RecIdea key={i.id} i={i} />)}</div></div>}
          <p className="text-sm"><Link href="/student/skills" className="text-brand-700 hover:underline">Update your skills</Link> after you learn something new; matches recalculate automatically.</p>
        </>
      )}
    </div>
  );
}

function RecIdea({ i }: { i: { id: string; title: string; difficulty: string; covers: string[] } }) {
  const save = useMutation({ mutationFn: () => api.post(`/project-ideas/${i.id}/save`), onSuccess: () => toast.success("Saved to your project ideas") });
  return (
    <Card className="p-4">
      <p className="font-semibold">{i.title}</p>
      <p className="mt-1 text-xs text-slate-500">{i.difficulty} · builds {i.covers.join(", ")}</p>
      <div className="mt-3 flex gap-2"><Button size="sm" loading={save.isPending} onClick={() => save.mutate()}>Save idea</Button><Button size="sm" variant="outline" asChild><Link href="/student/project-ideas?tab=saved">My ideas</Link></Button></div>
    </Card>
  );
}
