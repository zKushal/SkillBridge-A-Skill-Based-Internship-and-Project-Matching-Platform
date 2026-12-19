"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import type { OrgAnalytics } from "@/lib/types";
import { useOrg } from "@/lib/auth";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Spinner, StatCard, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";


export default function ProviderDashboard() {
  const { org } = useOrg();
  return (
    <div className="space-y-6">
      <PageHeader title="Dashboard" description={org?.organization_name} actions={<Button asChild><Link href="/provider/opportunities/new">Post an opportunity</Link></Button>} />
      {org && org.verification_status !== "verified" && (
        <Alert tone="amber" title={`Verification status: ${label(org.verification_status)}`}>
          You can prepare drafts now. Publishing opportunities requires administrator verification. <Link href="/provider/verification" className="underline">Check verification</Link>
        </Alert>
      )}
      <WithOrg requireVerified>{(orgId) => <Overview orgId={orgId} />}</WithOrg>
    </div>
  );
}

function Overview({ orgId }: { orgId: string }) {
  const r = useQuery({ queryKey: ["org-analytics", orgId], queryFn: () => api.get<OrgAnalytics>(`/analytics/organizations/${orgId}`) });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const d = r.data!;
  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Published" value={`${d.opportunities.published}/${d.opportunities.total}`} hint="opportunities" />
        <StatCard label="Views" value={d.views} />
        <StatCard label="Applications" value={d.applications} />
        <StatCard label="Shortlisted" value={d.shortlisted} />
        <StatCard label="Strong matches" value={d.matching.strong} hint={d.matching.average != null ? `avg score ${d.matching.average}%` : undefined} />
      </div>
      <Card><CardHeader title="Last 30 days" /><CardBody className="h-64">
        <ResponsiveContainer><AreaChart data={d.timeseries}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" fontSize={11} tickFormatter={(x) => x.slice(5)} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip />
          <Area type="monotone" dataKey="views" stroke="#59a1ff" fill="#d9eaff" /><Area type="monotone" dataKey="applications" stroke="#1d5ef1" fill="#bcdaff" /></AreaChart></ResponsiveContainer>
      </CardBody></Card>
      <Card><CardHeader title="Listings" /><CardBody>
        {d.listing_performance.length ? <Table><thead><tr><Th>Title</Th><Th>Status</Th><Th>Views</Th><Th>Applications</Th></tr></thead><tbody>{d.listing_performance.map((o) => (
          <tr key={o.id}><Td><Link className="text-brand-700 hover:underline" href={`/provider/opportunities/${o.id}`}>{o.title}</Link></Td><Td><StatusBadge status={o.status} /></Td><Td>{o.views}</Td><Td>{o.applications}</Td></tr>))}</tbody></Table>
          : <EmptyState title="No opportunities yet" action={<Button asChild size="sm"><Link href="/provider/opportunities/new">Create one</Link></Button>} />}
      </CardBody></Card>
    </>
  );
}
