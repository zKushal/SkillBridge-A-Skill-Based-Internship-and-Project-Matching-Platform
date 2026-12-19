"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Circle } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage, fileUrl } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";

type V = {
  status: string; email_verified: boolean; has_registration_certificate: boolean; can_submit: boolean; can_publish: boolean; notice: string;
  requests: { id: string; status: string; submitted_at: string; decided_at: string | null; decision_reason: string | null; submission_note: string | null }[];
  history: { id: string; action: string; from_status: string | null; to_status: string; note: string | null; created_at: string }[];
};
type Doc = { id: string; document_type: string; description: string | null; review_status: string; file_name: string; content_type: string; size_bytes: number; created_at: string; file_id?: string };

export default function Verification() {
  return <div><PageHeader title="Organization verification" /><WithOrg>{(orgId, role) => <Inner orgId={orgId} canManage={["owner", "hr_manager"].includes(role)} />}</WithOrg></div>;
}

function Inner({ orgId, canManage }: { orgId: string; canManage: boolean }) {
  const qc = useQueryClient();
  const v = useQuery({ queryKey: ["verification", orgId], queryFn: () => api.get<V>(`/organization-verification/${orgId}`) });
  const docs = useQuery({ queryKey: ["org-docs", orgId], queryFn: () => api.get<Doc[]>(`/organizations/${orgId}/documents`) });
  const [note, setNote] = React.useState("");
  const [file, setFile] = React.useState<File>();
  const [dtype, setDtype] = React.useState("supporting");
  const [desc, setDesc] = React.useState("");
  const [delDoc, setDelDoc] = React.useState<Doc | null>(null);
  const inv = () => { qc.invalidateQueries({ queryKey: ["verification", orgId] }); qc.invalidateQueries({ queryKey: ["org-docs", orgId] }); qc.invalidateQueries({ queryKey: ["me"] }); };
  const submit = useMutation({ mutationFn: () => api.post(`/organization-verification/${orgId}/submit`, { note: note || null }), onSuccess: () => { toast.success("Submitted for review"); setNote(""); inv(); } });
  const upload = useMutation({
    mutationFn: () => { const fd = new FormData(); fd.append("file", file!); fd.append("document_type", dtype); if (desc) fd.append("description", desc); return api.post(`/organizations/${orgId}/documents`, fd); },
    onSuccess: () => { toast.success("Document uploaded"); setFile(undefined); setDesc(""); inv(); },
  });
  const del = useMutation({ mutationFn: (id: string) => api.del(`/organizations/${orgId}/documents/${id}`), onSuccess: () => { toast.success("Deleted"); setDelDoc(null); inv(); } });
  if (v.isLoading) return <Spinner />;
  if (v.error) return <ErrorState error={v.error} />;
  const d = v.data!;
  const latest = d.requests[0];
  const step = (ok: boolean, t: string) => <li className="flex items-center gap-2">{ok ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className="h-4 w-4 text-slate-300" />}{t}</li>;
  return (
    <div className="space-y-6">
      <Alert tone="blue">{d.notice}</Alert>
      <Card><CardHeader title="Status" action={<StatusBadge status={d.status} />} /><CardBody className="space-y-4">
        <ul className="space-y-2 text-sm">
          {step(d.email_verified, "Email address verified")}
          {step(d.has_registration_certificate, "Registration certificate uploaded")}
          {step(["under_review", "verified"].includes(d.status), "Submitted for administrator review")}
          {step(d.status === "verified", "Verified by an administrator; publishing enabled")}
        </ul>
        {latest?.decision_reason && <Alert tone={d.status === "verified" ? "green" : "amber"} title="Administrator feedback">{latest.decision_reason}</Alert>}
        {d.status === "under_review" && <Alert tone="amber">Your organization is under review. Documents are locked until a decision is made.</Alert>}
        {canManage && d.can_submit && (
          <div className="space-y-3 border-t pt-4">
            <Field label="Note to the reviewer (optional)"><Textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
            <Button loading={submit.isPending} onClick={() => submit.mutate()}>Submit for verification</Button>
          </div>
        )}
        {!d.email_verified && <Alert tone="amber">Verify your email address first. Use “Resend email” at the top of the page if needed.</Alert>}
      </CardBody></Card>
      <Card><CardHeader title="Documents" description="Private: visible only to your organization and administrators." /><CardBody className="space-y-4">
        {docs.isLoading ? <Spinner /> : docs.data?.length ? (
          <Table><thead><tr><Th>Type</Th><Th>File</Th><Th>Uploaded</Th><Th>Review</Th><Th /></tr></thead><tbody>{docs.data.map((x) => (
            <tr key={x.id}><Td>{label(x.document_type)}{x.description && <div className="text-xs text-slate-500">{x.description}</div>}</Td>
              <Td>{x.file_id ? <a className="text-brand-700 hover:underline" href={fileUrl(x.file_id)} target="_blank" rel="noreferrer">{x.file_name}</a> : x.file_name} <span className="text-xs text-slate-400">({Math.round(x.size_bytes / 1024)} KB)</span></Td>
              <Td>{fmtDate(x.created_at)}</Td><Td><StatusBadge status={x.review_status} /></Td>
              <Td>{canManage && !["under_review", "verified"].includes(d.status) && <Button size="sm" variant="ghost" onClick={() => setDelDoc(x)}>Delete</Button>}</Td></tr>))}</tbody></Table>
        ) : <EmptyState title="No documents uploaded" />}
        {canManage && d.status !== "under_review" && (
          <form className="grid items-end gap-3 border-t pt-4 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); if (file) upload.mutate(); }}>
            <Field label="Type" required><Select value={dtype} onChange={(e) => setDtype(e.target.value)}>{["registration_certificate", "pan_vat", "supporting", "other"].map((x) => <option key={x} value={x}>{label(x)}</option>)}</Select></Field>
            <Field label="Description"><Input value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={300} /></Field>
            <Field label="File (PDF/JPG/PNG/WEBP, max 10 MB)" required><Input type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" onChange={(e) => setFile(e.target.files?.[0])} /></Field>
            <Button type="submit" disabled={!file} loading={upload.isPending}>Upload</Button>
          </form>
        )}
        {upload.error && <Alert tone="red">{errorMessage(upload.error)}</Alert>}
      </CardBody></Card>
      <Card><CardHeader title="History" /><CardBody>
        {d.history.length ? <ul className="space-y-2 text-sm">{d.history.map((h) => <li key={h.id}><span className="text-slate-500">{fmtDate(h.created_at, true)}</span> · {label(h.action)}: {h.from_status ? `${label(h.from_status)} → ` : ""}{label(h.to_status)}{h.note ? ` — ${h.note}` : ""}</li>)}</ul> : <p className="text-sm text-slate-500">No history yet.</p>}
      </CardBody></Card>
      <ConfirmDialog open={!!delDoc} onOpenChange={(o) => !o && setDelDoc(null)} title="Delete this document?" destructive confirmLabel="Delete" loading={del.isPending} onConfirm={() => delDoc && del.mutate(delDoc.id)} />
    </div>
  );
}
