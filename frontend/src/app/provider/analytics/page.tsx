"use client";
import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import type { OrgAnalytics } from "@/lib/types";
import { label } from "@/lib/utils";
import { Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Spinner, StatCard, Table, Td, Th } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";

export default function Page() {
  return <div className="space-y-6"><PageHeader title="Analytics" description="Calculated from your organization's real listings, views and applications." /><WithOrg requireVerified>{(orgId) => <Inner orgId={orgId} />}</WithOrg></div>;
}

function Inner({ orgId }: { orgId: string }) {
  const r = useQuery({ queryKey: ["org-analytics", orgId], queryFn: () => api.get<OrgAnalytics>(`/analytics/organizations/${orgId}`) });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const d = r.data!;
  const status = Object.entries(d.applications_by_status).map(([k, v]) => ({ status: label(k), count: v }));
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Views" value={d.views} />
        <StatCard label="Applications" value={d.applications} />
        <StatCard label="View → application" value={d.conversion_rate != null ? `${d.conversion_rate}%` : "—"} hint={d.conversion_rate == null ? "no views yet" : undefined} />
        <StatCard label="Matched candidates" value={d.matching.candidates} hint={`${d.matching.strong} strong (score ≥60%)`} />
      </div>
      <Card><CardHeader title="Views and applications, last 30 days" /><CardBody className="h-64">
        <ResponsiveContainer><AreaChart data={d.timeseries}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" fontSize={11} tickFormatter={(x) => x.slice(5)} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip />
          <Area type="monotone" dataKey="views" stroke="#59a1ff" fill="#d9eaff" /><Area type="monotone" dataKey="applications" stroke="#1d5ef1" fill="#bcdaff" /></AreaChart></ResponsiveContainer>
      </CardBody></Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Applications by status" /><CardBody className="h-64">
          {status.length ? <ResponsiveContainer><BarChart data={status} layout="vertical" margin={{ left: 40 }}><XAxis type="number" allowDecimals={false} fontSize={11} /><YAxis type="category" dataKey="status" fontSize={11} width={110} /><Tooltip /><Bar dataKey="count" fill="#1d5ef1" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer> : <EmptyState title="No applications yet" />}
        </CardBody></Card>
        <Card><CardHeader title="Most common applicant skills" /><CardBody className="h-64">
          {d.applicant_skills.length ? <ResponsiveContainer><BarChart data={d.applicant_skills.slice(0, 10)} layout="vertical" margin={{ left: 40 }}><XAxis type="number" allowDecimals={false} fontSize={11} /><YAxis type="category" dataKey="skill" fontSize={11} width={110} /><Tooltip /><Bar dataKey="applicants" fill="#59a1ff" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer> : <EmptyState title="No applicant data yet" />}
        </CardBody></Card>
      </div>
      <Card><CardHeader title="Listing performance" /><CardBody>
        {d.listing_performance.length ? <Table><thead><tr><Th>Title</Th><Th>Status</Th><Th>Views</Th><Th>Applications</Th><Th>Conversion</Th></tr></thead><tbody>{d.listing_performance.map((o) => (
          <tr key={o.id}><Td>{o.title}</Td><Td>{label(o.status)}</Td><Td>{o.views}</Td><Td>{o.applications}</Td><Td>{o.views ? `${Math.round((o.applications / o.views) * 1000) / 10}%` : "—"}</Td></tr>))}</tbody></Table> : <EmptyState title="No listings" />}
      </CardBody></Card>
    </div>
  );
}
