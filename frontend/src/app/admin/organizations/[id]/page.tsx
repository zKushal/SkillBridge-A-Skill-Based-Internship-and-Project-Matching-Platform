"use client";
import * as React from "react";
import { use } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage, fileUrl } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, KV, PageHeader, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { ReasonDialog } from "@/components/admin/reason-dialog";

type Org = Record<string, unknown> & { id: string; name: string; verification_status: string; official_email: string; website: string | null };
type Doc = { id: string; document_type: string; description: string | null; review_status: string; file_name: string; content_type: string; size_bytes: number; created_at: string; file_id: string | null };
type Detail = {
  organization: Org; documents: Doc[]; opportunities: number; notice: string;
  members: { id: string; user_id: string; full_name: string; email: string; role: string; email_verified: boolean; active: boolean }[];
  requests: { id: string; status: string; submitted_at: string; decided_at: string | null; decision_reason: string | null; review_notes: string | null; submission_note: string | null }[];
  history: { action: string; from: string | null; to: string; note: string | null; actor: string | null; at: string }[];
};

const DECISIONS: Record<string, { label: string; destructive?: boolean; reason: boolean; notes?: boolean; desc?: string }> = {
  approve: { label: "Approve verification", reason: false, notes: true, desc: "The organization will be able to publish opportunities. Confirm you have checked its documents." },
  request_corrections: { label: "Request corrections", reason: true, notes: true },
  reject: { label: "Reject", destructive: true, reason: true, notes: true },
  suspend: { label: "Suspend", destructive: true, reason: true, desc: "Published opportunities will be paused." },
  revoke: { label: "Revoke verification", destructive: true, reason: true, desc: "Published opportunities will be paused." },
  reinstate: { label: "Reinstate for re-review", reason: false },
};

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const qc = useQueryClient();
  const [decision, setDecision] = React.useState<string | null>(null);
  const r = useQuery({ queryKey: ["admin-org", id], queryFn: () => api.get<Detail>(`/admin/organizations/${id}`) });
  const inv = () => { qc.invalidateQueries({ queryKey: ["admin-org", id] }); qc.invalidateQueries({ queryKey: ["admin-verif"] }); qc.invalidateQueries({ queryKey: ["admin-orgs"] }); };
  const decide = useMutation({
    mutationFn: ({ decision, reason, notes }: { decision: string; reason: string; notes: string }) => api.post(`/admin/organizations/${id}/decision`, { decision, reason: reason || null, notes: notes || null }),
    onSuccess: () => { toast.success("Decision recorded; the organization was notified"); setDecision(null); inv(); },
  });
  const review = useMutation({
    mutationFn: ({ doc, status }: { doc: string; status: string }) => api.post(`/admin/organizations/${id}/documents/${doc}`, { review_status: status }),
    onSuccess: () => { toast.success("Document review saved"); inv(); },
  });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const d = r.data!;
  const o = d.organization;
  const st = o.verification_status;
  const available =
    ["under_review", "corrections_requested", "email_verified", "rejected"].includes(st)
      ? ["approve", "request_corrections", "reject", "suspend"]
      : st === "suspended"
        ? ["reinstate"]
        : st === "verified"
          ? ["revoke", "suspend"]
          : ["suspend"];
  const dd = decision ? DECISIONS[decision] : null;
  const s = (k: string) => (o[k] == null || o[k] === "" ? "—" : String(o[k]));
  return (
    <div className="space-y-6">
      <PageHeader title={o.name} description={<StatusBadge status={st} />} actions={<>
        <Button variant="outline" asChild><Link href="/admin/verification">Back</Link></Button>
        {available.map((k) => <Button key={k} variant={DECISIONS[k].destructive ? "destructive" : k === "approve" ? "default" : "outline"} onClick={() => setDecision(k)}>{DECISIONS[k].label}</Button>)}
      </>} />
      <Alert tone="amber">{d.notice}</Alert>
      <Card><CardHeader title="Registration details" /><CardBody><KV items={[
        ["Type", label(s("org_type"))], ["Industry", s("industry")], ["Registration number", s("registration_number")], ["PAN / VAT", s("pan_vat_number")],
        ["Website", o.website ? <a key="w" className="text-brand-700 hover:underline" href={o.website} target="_blank" rel="noopener noreferrer">{o.website}</a> : "—"],
        ["Official email", s("official_email")], ["Phone", s("contact_phone")], ["Established", s("established_date")],
        ["Address", [o.address, o.city, o.province, o.country, o.postal_code].filter(Boolean).join(", ") || "—"], ["Size", s("company_size")],
        ["Registered", fmtDate(String(o.created_at))], ["Opportunities", d.opportunities], ["Demo record", o.is_demo ? "Yes (fictional)" : "No"],
      ]} />{typeof o.description === "string" && o.description && <p className="mt-4 whitespace-pre-line text-sm text-slate-700">{o.description}</p>}</CardBody></Card>
      <Card><CardHeader title="Registration documents" description="Private files. Opened only through an authenticated, access-checked link." /><CardBody>
        {d.documents.length ? <Table><thead><tr><Th>Type</Th><Th>File</Th><Th>Uploaded</Th><Th>Review</Th></tr></thead><tbody>{d.documents.map((doc) => (
          <tr key={doc.id}><Td>{label(doc.document_type)}{doc.description && <p className="text-xs text-slate-500">{doc.description}</p>}</Td>
            <Td>{doc.file_id ? <a className="text-brand-700 hover:underline" href={fileUrl(doc.file_id)} target="_blank" rel="noopener noreferrer">{doc.file_name}</a> : doc.file_name}<span className="ml-1 text-xs text-slate-500">({Math.round(doc.size_bytes / 1024)} KB)</span></Td>
            <Td>{fmtDate(doc.created_at)}</Td>
            <Td><Select className="h-8 w-36" value={doc.review_status} onChange={(e) => review.mutate({ doc: doc.id, status: e.target.value })} aria-label={`Review ${doc.file_name}`}>
              {["pending", "accepted", "rejected"].map((x) => <option key={x} value={x}>{label(x)}</option>)}</Select></Td></tr>))}</tbody></Table>
          : <EmptyState title="No documents uploaded" description="Request corrections if documents are required." />}
      </CardBody></Card>
      <Card><CardHeader title="Members" /><CardBody>
        <Table><thead><tr><Th>Name</Th><Th>Email</Th><Th>Role</Th><Th>Email verified</Th><Th>Active</Th></tr></thead><tbody>{d.members.map((m) => (
          <tr key={m.id}><Td><Link className="text-brand-700 hover:underline" href={`/admin/users/${m.user_id}`}>{m.full_name}</Link></Td><Td>{m.email}</Td><Td>{label(m.role)}</Td><Td>{m.email_verified ? "Yes" : "No"}</Td><Td>{m.active ? "Yes" : "No"}</Td></tr>))}</tbody></Table>
      </CardBody></Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Verification requests" /><CardBody className="space-y-3">
          {d.requests.length ? d.requests.map((q) => (
            <div key={q.id} className="rounded-md border border-slate-200 p-3 text-sm">
              <div className="flex justify-between"><StatusBadge status={q.status} /><span className="text-xs text-slate-500">{fmtDate(q.submitted_at, true)}</span></div>
              {q.submission_note && <p className="mt-1 text-slate-600">Note: {q.submission_note}</p>}
              {q.decision_reason && <p className="mt-1 text-slate-700">Reason: {q.decision_reason}</p>}
              {q.review_notes && <p className="mt-1 text-xs text-amber-700">Internal: {q.review_notes}</p>}
            </div>)) : <EmptyState title="No requests yet" />}
        </CardBody></Card>
        <Card><CardHeader title="Status history" /><CardBody>
          {d.history.length ? <ol className="space-y-2 text-sm">{d.history.map((h, i) => (
            <li key={i} className="border-l-2 border-slate-200 pl-3"><span className="font-medium">{label(h.action)}</span> {h.from ? `${label(h.from)} → ` : ""}{label(h.to)}
              <div className="text-xs text-slate-500">{fmtDate(h.at, true)}{h.actor ? ` · ${h.actor}` : ""}</div>{h.note && <p className="text-slate-600">{h.note}</p>}</li>))}</ol>
            : <EmptyState title="No history" />}
        </CardBody></Card>
      </div>
      {dd && <ReasonDialog open onOpenChange={(x) => !x && setDecision(null)} title={dd.label} description={dd.desc} required={dd.reason} withNotes={dd.notes}
        destructive={dd.destructive} confirmLabel={dd.label} loading={decide.isPending} error={decide.error ? errorMessage(decide.error) : null}
        onConfirm={(reason, notes) => decide.mutate({ decision: decision!, reason, notes })} />}
    </div>
  );
}
