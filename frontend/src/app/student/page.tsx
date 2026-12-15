"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CheckCircle2, Circle } from "lucide-react";
import { api, type Paged } from "@/lib/api";
import { useMe } from "@/lib/auth";
import type { Opportunity } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Progress, Spinner, StatCard } from "@/components/ui/misc";
import { OpportunityCard } from "@/components/opportunity/opportunity-card";

type Analytics = {
  profile_completion: { percent: number; items: { key: string; label: string; done: boolean }[] };
  applications_total: number; applications_by_status: Record<string, number>; saved_opportunities: number;
  recommended_opportunities: number; average_compatibility: number | null;
  skills_by_proficiency: Record<string, number>; skill_growth: { month: string; added: number }[];
  most_requested_skills: { skill: string; count: number; you_have: boolean }[];
};

export default function StudentDashboard() {
  const { data: me } = useMe();
  const a = useQuery({ queryKey: ["student-analytics"], queryFn: () => api.get<Analytics>("/analytics/student"), enabled: !!me?.email_verified });
  const recs = useQuery({ queryKey: ["recommendations", "top"], queryFn: () => api.get<Paged<Opportunity>>("/recommendations", { page_size: 4 }), enabled: !!me?.email_verified });
  if (me && !me.email_verified) return (
    <div><PageHeader title={`Welcome, ${me.full_name.split(" ")[0]}`} />
      <EmptyState title="Verify your email to get started" description="We sent a verification link to your email. Once verified, you can build your profile and get matched." /></div>
  );
  if (a.isLoading) return <Spinner />;
  if (a.error) return <ErrorState error={a.error} retry={() => a.refetch()} />;
  const d = a.data!;
  const prof = Object.entries(d.skills_by_proficiency).map(([k, v]) => ({ level: label(k), count: v }));
  const statusData = Object.entries(d.applications_by_status).map(([k, v]) => ({ status: label(k), count: v }));
  return (
    <div className="space-y-6">
      <PageHeader title={`Welcome, ${me?.full_name.split(" ")[0] || ""}`} description="Your skills, matches and applications at a glance." actions={<Button asChild><Link href="/opportunities">Find opportunities</Link></Button>} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Profile completion" value={`${d.profile_completion.percent}%`} />
        <StatCard label="Recommended" value={d.recommended_opportunities} hint="score ≥ 40%" />
        <StatCard label="Applications" value={d.applications_total} />
        <StatCard label="Average compatibility" value={d.average_compatibility != null ? `${d.average_compatibility}%` : "—"} />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader title="Complete your profile" description="A complete profile gives more accurate matches." />
          <CardBody>
            <Progress value={d.profile_completion.percent} />
            <ul className="mt-4 space-y-2 text-sm">{d.profile_completion.items.map((i) => (
              <li key={i.key} className="flex items-center gap-2">{i.done ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className="h-4 w-4 text-slate-300" />}<span className={i.done ? "text-slate-500" : ""}>{i.label}</span></li>
            ))}</ul>
            <Button asChild variant="outline" className="mt-4 w-full"><Link href="/student/profile">Edit profile</Link></Button>
          </CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Top recommendations" action={<Link href="/student/recommendations" className="text-sm text-brand-700 hover:underline">View all</Link>} />
          <CardBody>
            {recs.isLoading ? <Spinner /> : recs.data?.items.length ? <div className="grid gap-3 md:grid-cols-2">{recs.data.items.map((o) => <OpportunityCard key={o.id} o={o} />)}</div>
              : <EmptyState title="No recommendations yet" description="Add skills and preferences; matches are calculated automatically when opportunities are published." action={<Button asChild size="sm"><Link href="/student/skills">Add skills</Link></Button>} />}
          </CardBody>
        </Card>
      </div>
      <ProfileAssistant />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card><CardHeader title="Skills by proficiency" /><CardBody className="h-56">
          {prof.some((p) => p.count) ? <ResponsiveContainer><BarChart data={prof}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="level" fontSize={12} /><YAxis allowDecimals={false} fontSize={12} /><Tooltip /><Bar dataKey="count" fill="#1d5ef1" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer> : <EmptyState title="No skills yet" />}
        </CardBody></Card>
        <Card><CardHeader title="Applications by status" /><CardBody className="h-56">
          {statusData.length ? <ResponsiveContainer><BarChart data={statusData} layout="vertical"><XAxis type="number" allowDecimals={false} fontSize={12} /><YAxis type="category" dataKey="status" width={110} fontSize={12} /><Tooltip /><Bar dataKey="count" fill="#59a1ff" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer> : <EmptyState title="No applications yet" />}
        </CardBody></Card>
        <Card><CardHeader title="Most requested skills" description="In open opportunities" /><CardBody>
          {d.most_requested_skills.length ? <ul className="space-y-1.5 text-sm">{d.most_requested_skills.slice(0, 8).map((s) => (
            <li key={s.skill} className="flex items-center justify-between"><span>{s.skill}</span><span className="flex items-center gap-2 text-xs text-slate-500">{s.count}{s.you_have ? <Badge tone="green">you have it</Badge> : <Badge tone="amber">gap</Badge>}</span></li>
          ))}</ul> : <EmptyState title="No data yet" />}
        </CardBody></Card>
      </div>
    </div>
  );
}

function ProfileAssistant() {
  const r = useQuery({ queryKey: ["profile-assistant"], queryFn: () => api.get<{ suggestions: { field: string; issue: string; suggestion: string }[]; note: string }>("/student-profiles/me/assistant") });
  if (!r.data?.suggestions.length) return null;
  return (
    <Card>
      <CardHeader title="Profile assistant" description={r.data.note} />
      <CardBody><ul className="space-y-3 text-sm">{r.data.suggestions.map((x, i) => (
        <li key={i} className="rounded-md border border-slate-100 p-3"><p className="font-medium text-slate-900">{x.issue} <Badge>{x.field}</Badge></p><p className="mt-1 text-slate-600">{x.suggestion}</p></li>
      ))}</ul>
      <Button asChild variant="outline" size="sm" className="mt-3"><Link href="/student/profile">Edit profile</Link></Button></CardBody>
    </Card>
  );
}
