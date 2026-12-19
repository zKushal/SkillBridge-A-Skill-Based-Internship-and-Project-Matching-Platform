"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Select } from "@/components/ui/form";
import { Alert, Card, EmptyState, ErrorState, PageHeader, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; organization_id: string; organization: string; org_type: string; country: string | null; submitted_at: string; status: string; submission_note: string | null; documents: number };

export default function Page() {
  const [status, setStatus] = React.useState("pending");
  const r = useQuery({ queryKey: ["admin-verif", status], queryFn: () => api.get<Row[]>("/admin/verification-requests", { status }) });
  return (
    <div>
      <PageHeader title="Verification queue" description="Oldest requests first." actions={
        <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Request status" className="w-52">
          {[["pending","Pending (review + corrections)"],["under_review","Under review"],["corrections_requested","Corrections requested"],["approved","Approved"],["rejected","Rejected"]].map(([v,l]) => <option key={v} value={v}>{l}</option>)}
        </Select>} />
      <Alert tone="amber" className="mb-4">Check registration documents, the official website and contact details. Email verification alone does not prove that an organization legally exists.</Alert>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? (
        <Card><Table><thead><tr><Th>Organization</Th><Th>Type</Th><Th>Country</Th><Th>Documents</Th><Th>Submitted</Th><Th>Status</Th></tr></thead><tbody>{r.data.map((v) => (
          <tr key={v.id}><Td><Link className="font-medium text-brand-700 hover:underline" href={`/admin/organizations/${v.organization_id}`}>{v.organization}</Link>{v.submission_note && <p className="text-xs text-slate-500">{v.submission_note}</p>}</Td>
            <Td>{label(v.org_type)}</Td><Td>{v.country || "—"}</Td><Td>{v.documents}</Td><Td>{fmtDate(v.submitted_at, true)}</Td><Td><StatusBadge status={v.status} /></Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="Nothing in this queue" />}
    </div>
  );
}
