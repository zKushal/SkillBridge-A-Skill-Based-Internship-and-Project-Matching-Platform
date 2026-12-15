"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; name: string; org_type: string; country: string | null; city: string | null; verification_status: string; website: string | null; created_at: string; verified_at: string | null; is_demo: boolean };
const STATUSES = ["incomplete", "pending_email_verification", "email_verified", "under_review", "corrections_requested", "verified", "rejected", "suspended"];

export default function Page() {
  const [q, setQ] = React.useState("");
  const [status, setStatus] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["admin-orgs", q, status, page], queryFn: () => api.get<Paged<Row>>("/admin/organizations", { q, status, page, page_size: 25 }) });
  return (
    <div>
      <PageHeader title="Organizations" />
      <div className="mb-4 grid gap-2 sm:grid-cols-2">
        <Input placeholder="Name or official email" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search organizations" />
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Name</Th><Th>Type</Th><Th>Location</Th><Th>Status</Th><Th>Registered</Th><Th>Verified</Th></tr></thead><tbody>{r.data.items.map((o) => (
          <tr key={o.id}><Td><Link className="font-medium text-brand-700 hover:underline" href={`/admin/organizations/${o.id}`}>{o.name}</Link>{o.is_demo && <Badge tone="amber" className="ml-2">demo</Badge>}</Td>
            <Td>{label(o.org_type)}</Td><Td>{[o.city, o.country].filter(Boolean).join(", ") || "—"}</Td><Td><StatusBadge status={o.verification_status} /></Td>
            <Td>{fmtDate(o.created_at)}</Td><Td>{o.verified_at ? fmtDate(o.verified_at) : "—"}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No organizations found" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
