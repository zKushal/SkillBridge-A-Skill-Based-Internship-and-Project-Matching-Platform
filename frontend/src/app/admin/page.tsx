"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import { label } from "@/lib/utils";
import { Input } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Spinner, StatCard } from "@/components/ui/misc";

type Stats = {
  users: { total: number; students: number; providers: number; suspended: number };
  organizations: { total: number; verified: number; pending: number; rejected: number; suspended: number };
  opportunities: { total: number; active: number; expired: number; pending_review: number };
  applications: { total: number }; projects: { total: number; ideas: number }; reports: { open: number; total: number };
  matching: { results: number; last_24h: number; notifications_sent: number }; email: Record<string, number>;
  ai_model: { model: string; status: string; error: string | null; enabled: boolean; fallback: string | null };
};
type Point = { date: string; count: number };
type Analytics = { user_growth: Point[]; provider_growth: Point[]; verified_organizations: Point[]; opportunities_published: Point[]; applications: Point[]; matching_activity: Point[]; logins: Point[]; reports: Point[]; skill_demand: { skill: string; count: number }[] };

const iso = (d: Date) => d.toISOString().slice(0, 10);

export default function AdminDashboard() {
  const [start, setStart] = React.useState(iso(new Date(Date.now() - 29 * 864e5)));
  const [end, setEnd] = React.useState(iso(new Date()));
  const s = useQuery({ queryKey: ["admin-stats"], queryFn: () => api.get<Stats>("/admin/stats") });
  const a = useQuery({ queryKey: ["admin-analytics", start, end], queryFn: () => api.get<Analytics>("/admin/analytics", { start, end }) });
  if (s.isLoading) return <Spinner />;
  if (s.error) return <ErrorState error={s.error} />;
  const d = s.data!;
  const merged = a.data ? a.data.user_growth.map((p, i) => ({
    date: p.date.slice(5), students: p.count, organizations: a.data!.provider_growth[i]?.count ?? 0,
    published: a.data!.opportunities_published[i]?.count ?? 0, applications: a.data!.applications[i]?.count ?? 0,
    logins: a.data!.logins[i]?.count ?? 0, matches: a.data!.matching_activity[i]?.count ?? 0,
  })) : [];
  return (
    <div className="space-y-6">
      <PageHeader title="Admin dashboard" description="All figures come from the live database." />
      {(d.organizations.pending > 0 || d.opportunities.pending_review > 0 || d.reports.open > 0) && (
        <Alert tone="amber" title="Waiting for review">
          <ul className="list-disc pl-5">
            {d.organizations.pending > 0 && <li><Link className="underline" href="/admin/verification">{d.organizations.pending} organization verification request(s)</Link></li>}
            {d.opportunities.pending_review > 0 && <li><Link className="underline" href="/admin/opportunities?status=pending_review">{d.opportunities.pending_review} opportunity(ies) pending review</Link></li>}
            {d.reports.open > 0 && <li><Link className="underline" href="/admin/reports">{d.reports.open} open report(s)</Link></li>}
          </ul>
        </Alert>
      )}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Users" value={d.users.total} hint={`${d.users.students} students · ${d.users.providers} providers · ${d.users.suspended} suspended`} />
        <StatCard label="Organizations" value={d.organizations.total} hint={`${d.organizations.verified} verified · ${d.organizations.pending} pending · ${d.organizations.rejected} rejected`} />
        <StatCard label="Opportunities" value={d.opportunities.total} hint={`${d.opportunities.active} active · ${d.opportunities.expired} expired`} />
        <StatCard label="Applications" value={d.applications.total} />
        <StatCard label="Projects" value={d.projects.total} hint={`${d.projects.ideas} curated ideas`} />
        <StatCard label="Match results" value={d.matching.results} hint={`${d.matching.last_24h} in last 24h · ${d.matching.notifications_sent} notifications`} />
        <StatCard label="Emails" value={Object.values(d.email).reduce((x, y) => x + y, 0)} hint={Object.entries(d.email).map(([k, v]) => `${v} ${k}`).join(" · ") || "none yet"} />
        <StatCard label="Semantic model" value={label(d.ai_model.status)} hint={d.ai_model.fallback ? `Fallback: ${d.ai_model.fallback}` : d.ai_model.model} />
      </div>
      <Card>
        <CardHeader title="Platform activity" action={<div className="flex items-center gap-2 text-sm"><Input type="date" value={start} onChange={(e) => setStart(e.target.value)} aria-label="Start date" className="h-8" /> to <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} aria-label="End date" className="h-8" /></div>} />
        <CardBody className="h-72">
          {a.isLoading ? <Spinner /> : a.error ? <ErrorState error={a.error} /> : (
            <ResponsiveContainer><LineChart data={merged}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" fontSize={11} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><Legend />
              <Line dataKey="students" stroke="#1d5ef1" dot={false} /><Line dataKey="organizations" stroke="#0f766e" dot={false} /><Line dataKey="published" stroke="#b45309" dot={false} />
              <Line dataKey="applications" stroke="#7c3aed" dot={false} /><Line dataKey="logins" stroke="#64748b" dot={false} /><Line dataKey="matches" stroke="#db2777" dot={false} /></LineChart></ResponsiveContainer>
          )}
        </CardBody>
      </Card>
      <Card><CardHeader title="Skills most requested by opportunities published in this range" /><CardBody className="h-72">
        {a.data?.skill_demand.length ? <ResponsiveContainer><BarChart data={a.data.skill_demand.slice(0, 15)}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="skill" fontSize={11} interval={0} angle={-30} textAnchor="end" height={60} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><Bar dataKey="count" fill="#1d5ef1" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer> : <EmptyState title="No published opportunities yet" />}
      </CardBody></Card>
    </div>
  );
}
