"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, type Paged } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Alert, Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatCard, StatusBadge, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; to: string; subject: string; template: string; status: string; attempts: number; last_error: string | null; sent_at: string | null; created_at: string };

export default function Page() {
  const qc = useQueryClient();
  const [status, setStatus] = React.useState("");
  const [q, setQ] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["admin-emails", status, q, page], queryFn: () => api.get<Paged<Row> & { stats: Record<string, number> }>("/admin/email-logs", { status, q, page, page_size: 25 }) });
  const retry = useMutation({ mutationFn: (id: string) => api.post(`/admin/email-logs/${id}/retry`), onSuccess: () => { toast.success("Retry queued"); qc.invalidateQueries({ queryKey: ["admin-emails"] }); } });
  return (
    <div>
      <PageHeader title="Email logs" description="Message bodies are not stored. One-time links (verification, password reset) are never resent; users must request a new link." />
      {r.data && <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-6">{["queued", "sending", "sent", "retrying", "failed", "skipped"].map((k) => <StatCard key={k} label={label(k)} value={r.data!.stats[k] || 0} />)}</div>}
      <Alert tone="blue" className="mb-4">In local development all emails are captured by Mailpit at http://localhost:8025 and are not delivered to real inboxes.</Alert>
      <div className="mb-4 grid gap-2 sm:grid-cols-2">
        <Input placeholder="Recipient or subject" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search emails" />
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option>{["queued", "sending", "sent", "retrying", "failed", "skipped"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Created</Th><Th>To</Th><Th>Subject</Th><Th>Template</Th><Th>Status</Th><Th>Attempts</Th><Th /></tr></thead><tbody>{r.data.items.map((e) => (
          <tr key={e.id}><Td>{fmtDate(e.created_at, true)}</Td><Td>{e.to}</Td><Td className="max-w-xs">{e.subject}{e.last_error && <p className="text-xs text-red-600">{e.last_error}</p>}</Td>
            <Td className="font-mono text-xs">{e.template}</Td><Td><StatusBadge status={e.status} />{e.sent_at && <p className="text-xs text-slate-500">{fmtDate(e.sent_at, true)}</p>}</Td><Td>{e.attempts}</Td>
            <Td>{(e.status === "failed" || e.status === "skipped") && <Button size="sm" variant="outline" loading={retry.isPending && retry.variables === e.id} onClick={() => retry.mutate(e.id)}>Retry</Button>}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No emails" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
