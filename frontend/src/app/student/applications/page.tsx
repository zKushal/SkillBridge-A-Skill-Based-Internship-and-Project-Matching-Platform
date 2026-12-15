"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { APPLICATION_STATUSES } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Select } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageHeader, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";

type Row = { id: string; status: string; submitted_at: string; updated_at: string; match_score_at_submission: number | null; opportunity: { id: string; title: string; organization: { name: string }; opportunity_type: string } };

export default function Apps() {
  const [status, setStatus] = React.useState("");
  const r = useQuery({ queryKey: ["applications", status], queryFn: () => api.get<Row[]>("/applications/mine", { status }) });
  return (
    <div>
      <PageHeader title="My applications" actions={<Select className="w-52" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status"><option value="">All statuses</option>{APPLICATION_STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}</Select>} />
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? (
        <Card><Table><thead><tr><Th>Opportunity</Th><Th>Organization</Th><Th>Type</Th><Th>Submitted</Th><Th>Last update</Th><Th>Score at submission</Th><Th>Status</Th></tr></thead>
          <tbody>{r.data.map((a) => (
            <tr key={a.id}>
              <Td><Link className="font-medium text-brand-700 hover:underline" href={`/student/applications/${a.id}`}>{a.opportunity.title}</Link></Td>
              <Td>{a.opportunity.organization.name}</Td><Td>{label(a.opportunity.opportunity_type)}</Td>
              <Td>{fmtDate(a.submitted_at)}</Td><Td>{fmtDate(a.updated_at)}</Td>
              <Td>{a.match_score_at_submission != null ? `${Math.round(a.match_score_at_submission)}%` : "—"}</Td><Td><StatusBadge status={a.status} /></Td>
            </tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No applications yet" description="Find an opportunity and apply in a few clicks." />}
    </div>
  );
}
