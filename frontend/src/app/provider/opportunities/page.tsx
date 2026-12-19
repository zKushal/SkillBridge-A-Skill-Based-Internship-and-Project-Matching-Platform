"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import type { Opportunity } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";

type Row = Opportunity & { application_count: number; view_count: number; updated_at: string };

export default function OppList() {
  return <div><PageHeader title="Opportunities" actions={<Button asChild><Link href="/provider/opportunities/new">New opportunity</Link></Button>} /><WithOrg requireVerified>{(orgId) => <Inner orgId={orgId} />}</WithOrg></div>;
}

function Inner({ orgId }: { orgId: string }) {
  const [status, setStatus] = React.useState("");
  const [q, setQ] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["org-opps", orgId, status, q, page], queryFn: () => api.get<Paged<Row>>(`/organizations/${orgId}/opportunities`, { status, q, page, page_size: 20 }) });
  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-2">
        <Input className="max-w-xs" placeholder="Search titles" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search" />
        <Select className="w-48" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option>{["draft", "pending_review", "published", "paused", "closed", "expired", "rejected"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Title</Th><Th>Type</Th><Th>Status</Th><Th>Deadline</Th><Th>Views</Th><Th>Applications</Th><Th>Updated</Th></tr></thead><tbody>{r.data.items.map((o) => (
          <tr key={o.id}><Td><Link className="font-medium text-brand-700 hover:underline" href={`/provider/opportunities/${o.id}`}>{o.title}</Link></Td><Td>{label(o.opportunity_type)}</Td><Td><StatusBadge status={o.status} /></Td>
            <Td>{fmtDate(o.application_deadline)}</Td><Td>{o.view_count}</Td><Td><Link className="text-brand-700 hover:underline" href={`/provider/applications?opportunity_id=${o.id}`}>{o.application_count}</Link></Td><Td>{fmtDate(o.updated_at)}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No opportunities" action={<Button asChild size="sm"><Link href="/provider/opportunities/new">Create one</Link></Button>} />}
      {r.data && <Pagination page={page} pageSize={20} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
