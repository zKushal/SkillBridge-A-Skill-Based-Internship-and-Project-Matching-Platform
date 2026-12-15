"use client";
import * as React from "react";
import { use } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Alert, Card, CardBody, CardHeader, EmptyState, ErrorState, KV, PageHeader, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { ReasonDialog } from "@/components/admin/reason-dialog";

type Detail = {
  id: string; full_name: string; email: string; phone: string | null; roles: string[]; status: string; suspension_reason: string | null;
  email_verified_at: string | null; created_at: string; last_login_at: string | null; applications: number;
  organizations: { id: string; name: string; role: string; active: boolean }[];
  login_history: { at: string; success: boolean; reason: string | null; ip: string | null }[];
  audit: { at: string; action: string; entity: string; details: Record<string, unknown> | null }[];
};

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const qc = useQueryClient();
  const { data: me } = useMe();
  const [action, setAction] = React.useState<string | null>(null);
  const r = useQuery({ queryKey: ["admin-user", id], queryFn: () => api.get<Detail>(`/admin/users/${id}`) });
  const m = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason: string }) => api.post(`/admin/users/${id}/status`, { action, reason: reason || null }),
    onSuccess: () => { toast.success("Account updated"); setAction(null); qc.invalidateQueries({ queryKey: ["admin-user", id] }); qc.invalidateQueries({ queryKey: ["admin-users"] }); },
  });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const u = r.data!;
  const self = me?.id === u.id;
  const actions = u.status === "suspended" ? ["unsuspend"] : u.status === "deactivated" ? ["activate"] : ["suspend", "deactivate"];
  return (
    <div className="space-y-6">
      <PageHeader title={u.full_name} description={u.email} actions={<>
        <Button variant="outline" asChild><Link href="/admin/users">Back</Link></Button>
        {!self && actions.map((a) => <Button key={a} variant={a === "suspend" || a === "deactivate" ? "destructive" : "default"} onClick={() => setAction(a)}>{label(a)}</Button>)}
      </>} />
      {self && <Alert tone="blue">You cannot change the status of your own account.</Alert>}
      {u.suspension_reason && <Alert tone="red" title="Suspended">{u.suspension_reason}</Alert>}
      <Card><CardBody><KV items={[
        ["Status", <StatusBadge key="s" status={u.status} />], ["Roles", u.roles.map(label).join(", ")],
        ["Email verified", u.email_verified_at ? fmtDate(u.email_verified_at, true) : "No"], ["Phone", u.phone || "—"],
        ["Joined", fmtDate(u.created_at)], ["Last login", u.last_login_at ? fmtDate(u.last_login_at, true) : "Never"],
        ["Applications", u.applications],
        ["Organizations", u.organizations.length ? u.organizations.map((o) => <Link key={o.id} className="mr-2 text-brand-700 hover:underline" href={`/admin/organizations/${o.id}`}>{o.name} ({label(o.role)}{o.active ? "" : ", inactive"})</Link>) : "—"],
      ]} /></CardBody></Card>
      <Card><CardHeader title="Recent sign-in attempts" /><CardBody>
        {u.login_history.length ? <Table><thead><tr><Th>When</Th><Th>Result</Th><Th>Reason</Th><Th>IP</Th></tr></thead><tbody>{u.login_history.map((l, i) => (
          <tr key={i}><Td>{fmtDate(l.at, true)}</Td><Td>{l.success ? "Success" : "Failed"}</Td><Td>{l.reason ? label(l.reason) : "—"}</Td><Td className="font-mono text-xs">{l.ip || "—"}</Td></tr>))}</tbody></Table> : <EmptyState title="No sign-ins recorded" />}
      </CardBody></Card>
      <Card><CardHeader title="Audit trail" /><CardBody>
        {u.audit.length ? <Table><thead><tr><Th>When</Th><Th>Action</Th><Th>Entity</Th><Th>Details</Th></tr></thead><tbody>{u.audit.map((a, i) => (
          <tr key={i}><Td>{fmtDate(a.at, true)}</Td><Td className="font-mono text-xs">{a.action}</Td><Td>{a.entity}</Td><Td className="max-w-md truncate font-mono text-xs">{a.details ? JSON.stringify(a.details) : ""}</Td></tr>))}</tbody></Table> : <EmptyState title="No audit entries" />}
      </CardBody></Card>
      <ReasonDialog open={!!action} onOpenChange={(o) => !o && setAction(null)} title={`${label(action || "")} ${u.full_name}`}
        description={action === "suspend" || action === "deactivate" ? "All of this user's sessions will be signed out." : undefined}
        required={action === "suspend" || action === "deactivate"} destructive={action === "suspend" || action === "deactivate"}
        confirmLabel={label(action || "")} loading={m.isPending} error={m.error ? errorMessage(m.error) : null}
        onConfirm={(reason) => action && m.mutate({ action, reason })} />
    </div>
  );
}
