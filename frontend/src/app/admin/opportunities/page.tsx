"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage, type Paged } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { ReasonDialog } from "@/components/admin/reason-dialog";

type Row = { id: string; title: string; organization: { id: string; name: string; verification_status: string }; opportunity_type: string; status: string; published_at: string | null; application_deadline: string | null; view_count: number; moderation_note: string | null; applications: number };
const STATUSES = ["draft", "pending_review", "published", "paused", "closed", "expired", "rejected"];

function actionsFor(status: string) {
  if (status === "pending_review") return ["approve", "reject"];
  if (status === "published") return ["pause", "reject", "remove"];
  if (status === "closed") return ["restore"];
  return ["remove"];
}

export default function Page() { return <Suspense fallback={<Spinner />}><Inner /></Suspense>; }

function Inner() {
  const qc = useQueryClient();
  const [status, setStatus] = React.useState(useSearchParams().get("status") || "");
  const [q, setQ] = React.useState("");
  const [page, setPage] = React.useState(1);
  const [act, setAct] = React.useState<{ id: string; title: string; action: string } | null>(null);
  const r = useQuery({ queryKey: ["admin-opps", status, q, page], queryFn: () => api.get<Paged<Row>>("/admin/opportunities", { status, q, page, page_size: 25 }) });
  const m = useMutation({
    mutationFn: ({ id, action, reason }: { id: string; action: string; reason: string }) => api.post(`/admin/opportunities/${id}/moderate`, { action, reason }),
    onSuccess: () => { toast.success("Moderation action saved; the organization was notified"); setAct(null); qc.invalidateQueries({ queryKey: ["admin-opps"] }); },
  });
  return (
    <div>
      <PageHeader title="Opportunities" description="Moderate listings. Every action needs a reason and is recorded." />
      <div className="mb-4 grid gap-2 sm:grid-cols-2">
        <Input placeholder="Title" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search titles" />
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Title</Th><Th>Organization</Th><Th>Type</Th><Th>Status</Th><Th>Views / apps</Th><Th>Deadline</Th><Th>Actions</Th></tr></thead><tbody>{r.data.items.map((o) => (
          <tr key={o.id}>
            <Td><Link className="font-medium text-brand-700 hover:underline" href={`/opportunities/${o.id}`} target="_blank">{o.title}</Link>{o.moderation_note && <p className="text-xs text-slate-500">Note: {o.moderation_note}</p>}</Td>
            <Td><Link className="hover:underline" href={`/admin/organizations/${o.organization.id}`}>{o.organization.name}</Link> <StatusBadge status={o.organization.verification_status} /></Td>
            <Td>{label(o.opportunity_type)}</Td><Td><StatusBadge status={o.status} /></Td><Td>{o.view_count} / {o.applications}</Td>
            <Td>{o.application_deadline ? fmtDate(o.application_deadline) : "—"}</Td>
            <Td><div className="flex flex-wrap gap-1">{actionsFor(o.status).map((a) => <Button key={a} size="sm" variant={a === "approve" || a === "restore" ? "default" : a === "pause" ? "outline" : "destructive"} onClick={() => setAct({ id: o.id, title: o.title, action: a })}>{label(a)}</Button>)}</div></Td>
          </tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No opportunities found" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
      <ReasonDialog open={!!act} onOpenChange={(o) => !o && setAct(null)} title={act ? `${label(act.action)}: ${act.title}` : ""}
        description={act?.action === "restore" ? "Restored listings return to draft so the organization can review them before republishing." : undefined}
        destructive={act?.action === "reject" || act?.action === "remove"} confirmLabel={label(act?.action || "")} loading={m.isPending}
        error={m.error ? errorMessage(m.error) : null} onConfirm={(reason) => act && m.mutate({ id: act.id, action: act.action, reason })} />
    </div>
  );
}
