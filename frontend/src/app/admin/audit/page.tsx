"use client";
import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { fmtDate } from "@/lib/utils";
import { Input } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; actor: string | null; actor_id: string | null; action: string; entity_type: string | null; entity_id: string | null; details: Record<string, unknown> | null; ip: string | null; created_at: string };

export default function Page() {
  const [action, setAction] = React.useState("");
  const [entity, setEntity] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["admin-audit", action, entity, page], queryFn: () => api.get<Paged<Row>>("/admin/audit-logs", { action, entity_type: entity, page, page_size: 50 }) });
  return (
    <div>
      <PageHeader title="Audit logs" description="Append-only record of security-relevant and administrative actions. Secrets and passwords are never logged." />
      <div className="mb-4 grid gap-2 sm:grid-cols-2">
        <Input placeholder="Action contains… (e.g. login, admin.organization)" value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} aria-label="Action" />
        <Input placeholder="Entity type (user, organization, opportunity…)" value={entity} onChange={(e) => { setEntity(e.target.value.trim()); setPage(1); }} aria-label="Entity type" />
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>When</Th><Th>Actor</Th><Th>Action</Th><Th>Entity</Th><Th>Details</Th><Th>IP</Th></tr></thead><tbody>{r.data.items.map((a) => (
          <tr key={a.id}><Td className="whitespace-nowrap">{fmtDate(a.created_at, true)}</Td><Td>{a.actor || "system"}</Td><Td className="font-mono text-xs">{a.action}</Td>
            <Td className="text-xs">{a.entity_type}{a.entity_id && <p className="font-mono text-[10px] text-slate-400">{a.entity_id}</p>}</Td>
            <Td className="max-w-md break-all font-mono text-xs">{a.details ? JSON.stringify(a.details) : ""}</Td><Td className="font-mono text-xs">{a.ip || ""}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No entries" />}
      {r.data && <Pagination page={page} pageSize={50} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
