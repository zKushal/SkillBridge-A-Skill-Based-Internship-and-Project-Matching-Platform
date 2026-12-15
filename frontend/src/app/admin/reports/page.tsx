"use client";
import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage, type Paged } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Select, Textarea } from "@/components/ui/form";
import { Alert, Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

type Report = { id: string; reporter: string | null; target_type: string; target_id: string; reason: string; details: string | null; status: string; created_at: string; resolution_note: string | null };
type Mod = { id: string; moderator: string | null; target_type: string; target_id: string; action: string; reason: string; created_at: string };

function targetLink(type: string, id: string) {
  if (type === "opportunity") return `/admin/opportunities`;
  if (type === "organization") return `/admin/organizations/${id}`;
  if (type === "user") return `/admin/users/${id}`;
  if (type === "project") return `/projects/${id}`;
  return null;
}

export default function Page() {
  return (
    <div>
      <PageHeader title="Reports & moderation" />
      <Tabs defaultValue="reports">
        <TabsList><TabsTrigger value="reports">Reports</TabsTrigger><TabsTrigger value="history">Moderation history</TabsTrigger></TabsList>
        <TabsContent value="reports"><Reports /></TabsContent>
        <TabsContent value="history"><History /></TabsContent>
      </Tabs>
    </div>
  );
}

function Reports() {
  const qc = useQueryClient();
  const [status, setStatus] = React.useState("open");
  const [page, setPage] = React.useState(1);
  const [sel, setSel] = React.useState<Report | null>(null);
  const [next, setNext] = React.useState("resolved");
  const [note, setNote] = React.useState("");
  const r = useQuery({ queryKey: ["admin-reports", status, page], queryFn: () => api.get<Paged<Report>>("/admin/reports", { status, page, page_size: 25 }) });
  const m = useMutation({
    mutationFn: () => api.post(`/admin/reports/${sel!.id}`, { status: next, note }),
    onSuccess: () => { toast.success("Report updated"); setSel(null); qc.invalidateQueries({ queryKey: ["admin-reports"] }); qc.invalidateQueries({ queryKey: ["admin-moderation"] }); },
  });
  return (
    <div>
      <Select className="mb-4 max-w-xs" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status"><option value="">All</option>{["open", "reviewing", "resolved", "dismissed"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>Reported</Th><Th>Reason</Th><Th>Reporter</Th><Th>When</Th><Th>Status</Th><Th /></tr></thead><tbody>{r.data.items.map((x) => {
          const href = targetLink(x.target_type, x.target_id);
          return (<tr key={x.id}><Td>{label(x.target_type)}{href && <> · <Link className="text-brand-700 hover:underline" href={href}>open</Link></>}<p className="font-mono text-[10px] text-slate-400">{x.target_id}</p></Td>
            <Td><span className="font-medium">{label(x.reason)}</span>{x.details && <p className="text-xs text-slate-600">{x.details}</p>}{x.resolution_note && <p className="text-xs text-emerald-700">Resolution: {x.resolution_note}</p>}</Td>
            <Td>{x.reporter || "—"}</Td><Td>{fmtDate(x.created_at, true)}</Td><Td><StatusBadge status={x.status} /></Td>
            <Td><Button size="sm" variant="outline" onClick={() => { setSel(x); setNext(x.status === "open" ? "reviewing" : "resolved"); setNote(""); }}>Update</Button></Td></tr>);
        })}</tbody></Table></Card>
      ) : <EmptyState title="No reports" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
      <Dialog open={!!sel} onOpenChange={(o) => !o && setSel(null)} title="Update report" footer={<Button loading={m.isPending} disabled={note.trim().length < 3} onClick={() => m.mutate()}>Save</Button>}>
        <div className="space-y-3">
          {m.error && <Alert tone="red">{errorMessage(m.error)}</Alert>}
          <p className="text-sm text-slate-600">To act on the reported content itself (pause a listing, suspend a user or organization), use the linked page; then resolve the report here.</p>
          <Field label="New status"><Select value={next} onChange={(e) => setNext(e.target.value)}>{["reviewing", "resolved", "dismissed"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select></Field>
          <Field label="Note (kept in the moderation history)"><Textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        </div>
      </Dialog>
    </div>
  );
}

function History() {
  const [type, setType] = React.useState("");
  const [page, setPage] = React.useState(1);
  const r = useQuery({ queryKey: ["admin-moderation", type, page], queryFn: () => api.get<Paged<Mod>>("/admin/moderation", { target_type: type, page, page_size: 25 }) });
  return (
    <div>
      <Select className="mb-4 max-w-xs" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }} aria-label="Target type"><option value="">All targets</option>{["user", "organization", "opportunity", "message", "project"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><Table><thead><tr><Th>When</Th><Th>Moderator</Th><Th>Target</Th><Th>Action</Th><Th>Reason</Th></tr></thead><tbody>{r.data.items.map((x) => (
          <tr key={x.id}><Td>{fmtDate(x.created_at, true)}</Td><Td>{x.moderator || "—"}</Td><Td>{label(x.target_type)}</Td><Td>{label(x.action)}</Td><Td className="max-w-md">{x.reason}</Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No moderation actions yet" />}
      {r.data && <Pagination page={page} pageSize={25} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
