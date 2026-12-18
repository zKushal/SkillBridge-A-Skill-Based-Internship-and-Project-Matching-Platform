"use client";
import * as React from "react";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, errorMessage } from "@/lib/api";
import { DIFFICULTIES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Alert, Card, CardBody, EmptyState, PageHeader, Spinner } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { IdeaCard, type Idea } from "@/components/projects/project-components";

type Gen = { levels: Record<string, Idea[]>; notice: string; source: string; llm_used: boolean };

export default function Page() { return <Suspense fallback={<Spinner />}><Ideas /></Suspense>; }

function Ideas() {
  const tab = useSearchParams().get("tab") || "generate";
  const settings = useQuery({ queryKey: ["public-settings"], queryFn: () => api.get<{ llm_enabled: boolean }>("/settings/public") });
  const saved = useQuery({ queryKey: ["saved-ideas"], queryFn: () => api.get<Idea[]>("/project-ideas/saved") });
  const history = useQuery({ queryKey: ["generated-ideas-history"], queryFn: () => api.get<Idea[]>("/project-ideas/generated") });
  const [f, setF] = React.useState({ skills: "", domain: "", difficulty: "", career_objective: "", technologies: "", learning_goals: "", use_llm: true });
  const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
  const gen = useMutation({
    mutationFn: () => api.post<Gen>("/project-ideas/generate", { skills: split(f.skills), domain: f.domain || null, difficulty: f.difficulty || null, career_objective: f.career_objective || null, technologies: split(f.technologies), learning_goals: split(f.learning_goals), use_llm: f.use_llm }),
    onSuccess: () => { history.refetch(); },
  });
  const savedIds = new Set(saved.data?.map((s) => s.id));
  return (
    <div>
      <PageHeader title="Project ideas" description="Personalised from your skills and goals. Ideas are suggestions; adapt them to your context." />
      <Tabs defaultValue={tab}>
        <TabsList>
          <TabsTrigger value="generate">Generate ideas</TabsTrigger>
          <TabsTrigger value="history">Previously generated ({history.data?.length ?? 0})</TabsTrigger>
          <TabsTrigger value="saved">My saved ideas ({saved.data?.length ?? 0})</TabsTrigger>
        </TabsList>
        <TabsContent value="generate" className="space-y-6">
          <Card><CardBody>
            <form className="grid gap-4 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); gen.reset(); gen.mutate(); }}>
              <Field label="Skills to use" hint="Leave empty to use your profile skills"><Input value={f.skills} onChange={(e) => setF({ ...f, skills: e.target.value })} placeholder="Python, SQL" /></Field>
              <Field label="Domain">
                <Select value={f.domain} onChange={(e) => setF({ ...f, domain: e.target.value })}>
                  <option value="">Any domain</option>
                  <option value="Software & Web">Software & Web</option>
                  <option value="AI & Data Science">AI & Data Science</option>
                  <option value="Mobile Apps">Mobile Apps</option>
                  <option value="Cybersecurity">Cybersecurity</option>
                  <option value="Cloud & DevOps">Cloud & DevOps</option>
                  <option value="FinTech">FinTech</option>
                  <option value="HealthTech">HealthTech</option>
                  <option value="EdTech">EdTech</option>
                  <option value="AgriTech">AgriTech</option>
                  <option value="E-Commerce">E-Commerce</option>
                  <option value="Civic & Social">Civic & Social</option>
                </Select>
              </Field>
              <Field label="Difficulty"><Select value={f.difficulty} onChange={(e) => setF({ ...f, difficulty: e.target.value })}><option value="">Any</option>{DIFFICULTIES.map((d) => <option key={d} value={d}>{label(d)}</option>)}</Select></Field>
              <Field label="Career objective"><Input value={f.career_objective} onChange={(e) => setF({ ...f, career_objective: e.target.value })} placeholder="Backend developer" /></Field>
              <Field label="Preferred technologies"><Input value={f.technologies} onChange={(e) => setF({ ...f, technologies: e.target.value })} placeholder="FastAPI, React" /></Field>
              <Field label="Skills I want to learn"><Input value={f.learning_goals} onChange={(e) => setF({ ...f, learning_goals: e.target.value })} placeholder="Docker" /></Field>
              <div className="flex items-center justify-between gap-3 sm:col-span-3">
                {settings.data?.llm_enabled ? <Checkbox checked={f.use_llm} onChange={(e) => setF({ ...f, use_llm: e.target.checked })} label="Also ask the configured AI model for extra ideas" /> : <span className="text-xs text-slate-500">Ideas come from the curated library, ranked for your profile.</span>}
                <Button type="submit" loading={gen.isPending}>Generate</Button>
              </div>
            </form>
          </CardBody></Card>
          {gen.error && <Alert tone="red">{errorMessage(gen.error)}</Alert>}
          {gen.data && <>
            {(f.difficulty ? DIFFICULTIES.filter((d) => d === f.difficulty) : DIFFICULTIES).map((lvl) => (
              <section key={lvl}><h2 className="mb-3 font-semibold">{label(lvl)}</h2>
                {gen.data.levels[lvl]?.length ? <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{gen.data.levels[lvl].map((i) => <IdeaCard key={i.id} idea={{ ...i, saved: savedIds.has(i.id) }} canSave />)}</div> : <p className="text-sm text-slate-500">No {lvl} ideas match these inputs.</p>}
              </section>))}
          </>}
        </TabsContent>
        <TabsContent value="history">
          {history.isLoading ? <Spinner /> : history.data?.length ? <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{history.data.map((i) => <IdeaCard key={i.id} idea={{ ...i, saved: savedIds.has(i.id) }} canSave />)}</div> : <EmptyState title="No previously generated ideas yet" />}
        </TabsContent>
        <TabsContent value="saved">
          {saved.isLoading ? <Spinner /> : saved.data?.length ? <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{saved.data.map((i) => <IdeaCard key={i.id} idea={i} canSave />)}</div> : <EmptyState title="No saved ideas yet" />}
        </TabsContent>
      </Tabs>
    </div>
  );
}
