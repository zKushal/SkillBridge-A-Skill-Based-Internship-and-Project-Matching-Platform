"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Building2, Compass, FileSearch, Lightbulb, Search, ShieldCheck, Sparkles, Users } from "lucide-react";
import * as React from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type { Opportunity } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form";
import { Card, EmptyState, Spinner } from "@/components/ui/misc";
import { OpportunityCard } from "@/components/opportunity/opportunity-card";

type Stats = { active_opportunities: number; verified_organizations: number; students: number; projects: number; skills_in_taxonomy: number };

export default function Landing() {
  const router = useRouter();
  const [q, setQ] = React.useState("");
  const stats = useQuery({ queryKey: ["public-stats"], queryFn: () => api.get<Stats>("/stats/public") });
  const featured = useQuery({ queryKey: ["featured"], queryFn: () => api.get<Opportunity[]>("/opportunities/featured", { limit: 6 }) });

  return (
    <>
      <section className="bg-gradient-to-b from-brand-50 to-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:py-24">
          <div className="max-w-3xl">
            <p className="mb-3 inline-flex items-center gap-2 rounded-full bg-white px-3 py-1 text-xs font-medium text-brand-700 ring-1 ring-brand-200"><Sparkles className="h-3.5 w-3.5" /> Skill-based, transparent matching</p>
            <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">Connect Skills. Discover Opportunities. Build Careers.</h1>
            <p className="mt-4 text-lg text-slate-600">SkillBridge matches students and fresh graduates with internships, jobs, volunteering, research and collaborative projects from verified organizations, and explains every match skill by skill.</p>
            <form className="mt-8 flex max-w-xl gap-2" onSubmit={(e) => { e.preventDefault(); router.push(`/opportunities?q=${encodeURIComponent(q)}`); }}>
              <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by skill, role or organization (e.g. Python internship)" className="h-11" aria-label="Search opportunities" />
              <Button size="lg" type="submit"><Search /> Search</Button>
            </form>
            <div className="mt-6 flex flex-wrap gap-3">
              <Button asChild size="lg"><Link href="/register/student">I am a student <ArrowRight /></Link></Button>
              <Button asChild size="lg" variant="outline"><Link href="/register/provider">I represent an organization</Link></Button>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-10">
        <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
          {[
            ["Open opportunities", stats.data?.active_opportunities],
            ["Verified organizations", stats.data?.verified_organizations],
            ["Active students", stats.data?.students],
            ["Open projects", stats.data?.projects],
            ["Skills in taxonomy", stats.data?.skills_in_taxonomy],
          ].map(([k, v]) => (
            <Card key={String(k)} className="p-4 text-center">
              <div className="text-2xl font-bold text-slate-900">{stats.isLoading ? "…" : (v ?? "—")}</div>
              <div className="text-xs text-slate-500">{k}</div>
            </Card>
          ))}
        </div>
        <p className="mt-2 text-xs text-slate-400">Live counts from the SkillBridge database.</p>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-10">
        <h2 className="mb-6 text-2xl font-bold">How it works</h2>
        <div className="grid gap-4 md:grid-cols-4">
          {[
            [Users, "Build a skill profile", "Add skills with proficiency, projects, certificates and a CV. CV skills are only added after you approve them."],
            [Compass, "Get explained matches", "Each recommendation shows matched, related and missing skills, and how the score was weighted."],
            [FileSearch, "Apply and track", "Apply in a few clicks and follow every status change, interview and message in one place."],
            [Lightbulb, "Close skill gaps", "See what to learn next for a career path or opportunity, with a roadmap and project ideas."],
          ].map(([Icon, t, d]) => {
            const I = Icon as typeof Users;
            return (
              <Card key={String(t)} className="p-5">
                <I className="h-6 w-6 text-brand-600" />
                <h3 className="mt-3 font-semibold">{String(t)}</h3>
                <p className="mt-1 text-sm text-slate-600">{String(d)}</p>
              </Card>
            );
          })}
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-10">
        <div className="mb-6 flex items-end justify-between">
          <h2 className="text-2xl font-bold">Latest opportunities</h2>
          <Link href="/opportunities" className="text-sm font-medium text-brand-700 hover:underline">Browse all</Link>
        </div>
        {featured.isLoading ? <Spinner /> : featured.data?.length ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{featured.data.map((o) => <OpportunityCard key={o.id} o={o} />)}</div>
        ) : <EmptyState title="No published opportunities yet" description="Verified organizations will publish opportunities here." />}
      </section>

      <section className="mx-auto max-w-7xl px-4 py-10">
        <Card className="grid gap-6 p-8 md:grid-cols-2">
          <div>
            <Building2 className="h-7 w-7 text-brand-600" />
            <h2 className="mt-3 text-xl font-bold">For organizations</h2>
            <p className="mt-2 text-sm text-slate-600">Register with your official documents. After an administrator reviews them, you can publish opportunities, see ranked candidates with transparent skill breakdowns, and manage applications and interviews.</p>
            <Button asChild className="mt-4"><Link href="/register/provider">Register your organization</Link></Button>
          </div>
          <div className="rounded-lg bg-slate-50 p-5 text-sm text-slate-600">
            <p className="flex items-center gap-2 font-semibold text-slate-800"><ShieldCheck className="h-4 w-4 text-emerald-600" /> Fair and transparent</p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>Matching uses skills, proficiency, education, experience and stated preferences only.</li>
              <li>Protected characteristics such as gender, age, religion or caste are never used.</li>
              <li>Scores are advisory. They support, and never replace, human decisions.</li>
              <li>A verified badge means an administrator reviewed submitted documents, not a legal certification.</li>
            </ul>
          </div>
        </Card>
      </section>
    </>
  );
}
