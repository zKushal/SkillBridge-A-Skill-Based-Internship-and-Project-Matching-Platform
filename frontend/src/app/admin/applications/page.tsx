"use client";
import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { APPLICATION_STATUSES } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatCard, StatusBadge, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; student: string; opportunity: string; organization: string; status: string; submitted_at: string };

export default function Page() {
  const [status, setStatus] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["admin-apps", status, page], queryFn: () => api.get<Paged<Row> & { by_status: Record<string, number> }>("/admin/applications", { status, page, page_size: 25 }) });
  return (
    <div>
      <PageHeader title="Applications" description="Platform-wide overview. Application content is managed by the organization and the student." />
      {r.data && <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">{Object.entries(r.data.by_status).map(([k, v]) => <StatCard key={k} label={label(k)} value={v} />)}</div>}
      <Select className="mb-4 max-w-xs" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option>{APPLICATION_STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Student</Th><Th>Opportunity</Th><Th>Organization</Th><Th>Status</Th><Th>Submitted</Th></tr></thead><tbody>{r.data.items.map((a) => (
          <tr key={a.id}><Td>{a.student}</Td><Td>{a.opportunity}</Td><Td>{a.organization}</Td><Td><StatusBadge status={a.status} /></Td><Td>{fmtDate(a.submitted_at)}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No applications" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
