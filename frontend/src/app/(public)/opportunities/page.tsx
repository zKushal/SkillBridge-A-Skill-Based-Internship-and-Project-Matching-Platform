"use client";
import * as React from "react";
import { Suspense } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { BookmarkPlus, Filter, Search, X } from "lucide-react";
import { toast } from "sonner";
import { api, type Paged } from "@/lib/api";
import { useMe } from "@/lib/auth";
import type { Opportunity } from "@/lib/types";
import { EDUCATION_LEVELS, EXPERIENCE_LEVELS, OPPORTUNITY_TYPES, WORK_ARRANGEMENTS } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, Pagination, Spinner } from "@/components/ui/misc";
import { OpportunityCard } from "@/components/opportunity/opportunity-card";

const MULTI = ["type", "work_arrangement", "experience_level", "skill"];

export default function SearchPage() {
  return <Suspense fallback={<Spinner />}><SearchInner /></Suspense>;
}

function SearchInner() {
  const sp = useSearchParams();
  const router = useRouter();
  const path = usePathname();
  const { data: me } = useMe();
  const isStudent = !!me?.roles.includes("student");
  const params = React.useMemo(() => {
    const o: Record<string, string | string[]> = {};
    sp.forEach((v, k) => {
      if (MULTI.includes(k)) o[k] = [...((o[k] as string[]) || []), v];
      else o[k] = v;
    });
    return o;
  }, [sp]);
  const [q, setQ] = React.useState((params.q as string) || "");
  const [showFilters, setShowFilters] = React.useState(false);
  const [skillInput, setSkillInput] = React.useState("");
  const cats = useQuery({ queryKey: ["opp-categories"], queryFn: () => api.get<{ id: string; name: string; slug: string }[]>("/opportunity-categories") });
  const page = Number(params.page || 1);

  const search = useQuery({
    queryKey: ["search", params],
    queryFn: () => api.get<Paged<Opportunity>>("/opportunity-search", { ...params, page_size: 12 }),
  });
  const saveSearch = useMutation({
    mutationFn: (name: string) => api.post("/opportunity-search/saved-searches", { name, params, alert_enabled: true }),
    onSuccess: () => { toast.success("Search saved. You will be alerted about new matches."); setSaveOpen(false); setSaveName(""); },
  });
  const [saveOpen, setSaveOpen] = React.useState(false);
  const [saveName, setSaveName] = React.useState("");

  function update(next: Record<string, string | string[] | undefined>, resetPage = true) {
    const merged = { ...params, ...next };
    if (resetPage) delete merged.page;
    const usp = new URLSearchParams();
    Object.entries(merged).forEach(([k, v]) => {
      if (v === undefined || v === "" || (Array.isArray(v) && !v.length)) return;
      if (Array.isArray(v)) v.forEach((x) => usp.append(k, x));
      else usp.set(k, v);
    });
    router.push(`${path}?${usp.toString()}`);
  }
  const toggle = (key: string, val: string) => {
    const cur = (params[key] as string[]) || [];
    update({ [key]: cur.includes(val) ? cur.filter((x) => x !== val) : [...cur, val] });
  };

  const filters = (
    <div className="space-y-5">
      <Field label="Opportunity type">
        <div className="grid grid-cols-1 gap-1.5">
          {OPPORTUNITY_TYPES.map((t) => <Checkbox key={t} label={label(t)} checked={((params.type as string[]) || []).includes(t)} onChange={() => toggle("type", t)} />)}
        </div>
      </Field>
      <Field label="Work arrangement">
        <div className="space-y-1.5">{WORK_ARRANGEMENTS.map((t) => <Checkbox key={t} label={label(t)} checked={((params.work_arrangement as string[]) || []).includes(t)} onChange={() => toggle("work_arrangement", t)} />)}</div>
      </Field>
      <Field label="Experience level">
        <div className="space-y-1.5">{EXPERIENCE_LEVELS.map((t) => <Checkbox key={t} label={label(t)} checked={((params.experience_level as string[]) || []).includes(t)} onChange={() => toggle("experience_level", t)} />)}</div>
      </Field>
      <Field label="Skills">
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (skillInput.trim()) { update({ skill: [...((params.skill as string[]) || []), skillInput.trim()] }); setSkillInput(""); } }}>
          <Input value={skillInput} onChange={(e) => setSkillInput(e.target.value)} placeholder="e.g. React" aria-label="Add skill filter" />
          <Button size="sm" variant="outline" type="submit">Add</Button>
        </form>
        <div className="flex flex-wrap gap-1">{((params.skill as string[]) || []).map((s) => (
          <button key={s} onClick={() => toggle("skill", s)} className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2 py-0.5 text-xs text-brand-700">{s}<X className="h-3 w-3" /></button>
        ))}</div>
      </Field>
      <Field label="Category">
        <Select value={(params.category as string) || ""} onChange={(e) => update({ category: e.target.value })}>
          <option value="">Any</option>
          {cats.data?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
        </Select>
      </Field>
      <Field label="Compensation">
        <Select value={(params.paid as string) || ""} onChange={(e) => update({ paid: e.target.value })}>
          <option value="">Any</option><option value="true">Paid only</option><option value="false">Unpaid only</option>
        </Select>
      </Field>
      <Field label="Minimum pay">
        <Input type="number" min={0} defaultValue={(params.salary_min as string) || ""} onBlur={(e) => update({ salary_min: e.target.value })} />
      </Field>
      <Field label="Education">
        <Select value={(params.education as string) || ""} onChange={(e) => update({ education: e.target.value })}>
          <option value="">Any</option>{EDUCATION_LEVELS.map((t) => <option key={t} value={t}>{label(t)} or below</option>)}
        </Select>
      </Field>
      <Field label="Location"><Input defaultValue={(params.location as string) || ""} onBlur={(e) => update({ location: e.target.value })} placeholder="City or country" /></Field>
      <Field label="Max duration (months)"><Input type="number" min={0} defaultValue={(params.max_duration_months as string) || ""} onBlur={(e) => update({ max_duration_months: e.target.value })} /></Field>
      <Field label="Posted within">
        <Select value={(params.posted_within_days as string) || ""} onChange={(e) => update({ posted_within_days: e.target.value })}>
          <option value="">Any time</option><option value="1">24 hours</option><option value="7">7 days</option><option value="30">30 days</option>
        </Select>
      </Field>
      <Field label="Deadline before"><Input type="date" defaultValue={(params.deadline_before as string) || ""} onChange={(e) => update({ deadline_before: e.target.value })} /></Field>
      <Button variant="outline" className="w-full" onClick={() => router.push(path)}>Clear all filters</Button>
    </div>
  );

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <h1 className="text-2xl font-bold">Find opportunities</h1>
      <form className="mt-4 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); update({ q }); }}>
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Keywords, skills, organizations" className="h-10 min-w-60 flex-1" aria-label="Keywords" />
        <Select value={(params.sort as string) || "relevance"} onChange={(e) => update({ sort: e.target.value })} className="h-10 w-48" aria-label="Sort">
          <option value="relevance">Most relevant</option><option value="newest">Newest</option><option value="deadline">Deadline soonest</option>
          <option value="compensation">Highest pay</option>{isStudent && <option value="compatibility">Best match for me</option>}
        </Select>
        <Button type="submit" className="h-10"><Search /> Search</Button>
        <Button type="button" variant="outline" className="h-10 lg:hidden" onClick={() => setShowFilters((v) => !v)}><Filter /> Filters</Button>
        {isStudent && <Button type="button" variant="outline" className="h-10" loading={saveSearch.isPending}
          onClick={() => setSaveOpen(true)}><BookmarkPlus /> Save search</Button>}
      </form>
      <div className="mt-6 grid gap-6 lg:grid-cols-[260px_1fr]">
        <aside className={showFilters ? "block" : "hidden lg:block"}><Card className="p-4">{filters}</Card></aside>
        <div>
          {search.isLoading ? <Spinner /> : search.error ? <ErrorState error={search.error} retry={() => search.refetch()} /> : search.data && search.data.items.length ? (
            <>
              <p className="mb-3 text-sm text-slate-500">{search.data.total} opportunit{search.data.total === 1 ? "y" : "ies"}</p>
              <div className="grid gap-4 md:grid-cols-2">{search.data.items.map((o) => <OpportunityCard key={o.id} o={o} />)}</div>
              <Pagination page={page} pageSize={search.data.page_size} total={search.data.total} onPage={(p) => update({ page: String(p) }, false)} />
            </>
          ) : <EmptyState title="No opportunities match your search" description="Try fewer filters or different keywords." />}
        </div>
      </div>
      <Dialog open={saveOpen} onOpenChange={setSaveOpen} title="Save this search" description="You can turn alerts off later under Saved."
        footer={<Button disabled={!saveName.trim()} loading={saveSearch.isPending} onClick={() => saveSearch.mutate(saveName.trim())}>Save</Button>}>
        <Field label="Name"><Input value={saveName} onChange={(e) => setSaveName(e.target.value)} placeholder="e.g. Remote React internships" autoFocus maxLength={100} /></Field>
      </Dialog>
    </div>
  );
}