"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; full_name: string; email: string; roles: string[]; status: string; email_verified: boolean; last_login_at: string | null; created_at: string; is_demo: boolean };
const STATUSES = ["pending_verification", "active", "suspended", "deactivated"];

export default function Page() {
  const [q, setQ] = React.useState("");
  const [role, setRole] = React.useState("");
  const [status, setStatus] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["admin-users", q, role, status, page], queryFn: () => api.get<Paged<Row>>("/admin/users", { q, role, status, page, page_size: 25 }) });
  return (
    <div>
      <PageHeader title="Users" />
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input placeholder="Name or email" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search users" />
        <Select value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} aria-label="Role"><option value="">All roles</option>{["student", "provider", "admin"].map((x) => <option key={x} value={x}>{label(x)}</option>)}</Select>
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option>{STATUSES.map((x) => <option key={x} value={x}>{label(x)}</option>)}</Select>
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Name</Th><Th>Email</Th><Th>Roles</Th><Th>Status</Th><Th>Last login</Th><Th>Joined</Th></tr></thead><tbody>{r.data.items.map((u) => (
          <tr key={u.id}><Td><Link className="font-medium text-brand-700 hover:underline" href={`/admin/users/${u.id}`}>{u.full_name}</Link>{u.is_demo && <Badge tone="amber" className="ml-2">demo</Badge>}</Td>
            <Td>{u.email}{!u.email_verified && <span className="ml-1 text-xs text-amber-700">(unverified)</span>}</Td><Td>{u.roles.map(label).join(", ")}</Td>
            <Td><StatusBadge status={u.status} /></Td><Td>{u.last_login_at ? fmtDate(u.last_login_at, true) : "Never"}</Td><Td>{fmtDate(u.created_at)}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No users found" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
