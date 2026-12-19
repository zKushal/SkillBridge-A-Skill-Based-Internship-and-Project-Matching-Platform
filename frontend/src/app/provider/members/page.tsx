"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { ORG_ROLES } from "@/lib/types";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner, StatusBadge, Table, Td, Th } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";

type Member = { id: string; user_id: string; full_name: string; email: string; role: string; job_title: string | null; is_active: boolean; created_at: string };
type Invite = { id: string; email: string; role: string; expires_at: string; accepted_at: string | null; revoked_at: string | null; created_at: string };
const ROLE_HELP: Record<string, string> = { owner: "Full control including members and documents", hr_manager: "Manage profile, opportunities, applications and interviews", recruiter: "Manage opportunities, applications and interviews", read_only: "View only" };

export default function Members() {
  return <div><PageHeader title="Team members" description="Invite colleagues and control what they can do." /><WithOrg requireVerified>{(orgId, role) => <Inner orgId={orgId} isOwner={role === "owner"} />}</WithOrg></div>;
}

function Inner({ orgId, isOwner }: { orgId: string; isOwner: boolean }) {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const members = useQuery({ queryKey: ["members", orgId], queryFn: () => api.get<Member[]>(`/organization-members/${orgId}`) });
  const invites = useQuery({ queryKey: ["invites", orgId], queryFn: () => api.get<Invite[]>(`/organization-members/${orgId}/invites`), enabled: isOwner });
  const [email, setEmail] = React.useState("");
  const [role, setRole] = React.useState("recruiter");
  const [remove, setRemove] = React.useState<Member | null>(null);
  const inv = () => { qc.invalidateQueries({ queryKey: ["members", orgId] }); qc.invalidateQueries({ queryKey: ["invites", orgId] }); };
  const invite = useMutation({ mutationFn: () => api.post(`/organization-members/${orgId}/invites`, { email, role }), onSuccess: () => { toast.success(`Invitation emailed to ${email}`); setEmail(""); inv(); } });
  const revoke = useMutation({ mutationFn: (id: string) => api.del(`/organization-members/${orgId}/invites/${id}`), onSuccess: () => { toast.success("Invitation revoked"); inv(); } });
  const change = useMutation({ mutationFn: (x: { id: string; role: string }) => api.patch(`/organization-members/${orgId}/${x.id}`, { role: x.role }), onSuccess: () => { toast.success("Role updated"); inv(); } });
  const del = useMutation({ mutationFn: (id: string) => api.del(`/organization-members/${orgId}/${id}`), onSuccess: () => { toast.success("Member removed"); setRemove(null); inv(); } });
  if (members.isLoading) return <Spinner />;
  if (members.error) return <ErrorState error={members.error} />;
  return (
    <div className="space-y-6">
      <Card><CardHeader title="Members" /><CardBody>
        <Table><thead><tr><Th>Name</Th><Th>Email</Th><Th>Role</Th><Th>Since</Th><Th>Status</Th><Th /></tr></thead><tbody>{members.data!.map((m) => (
          <tr key={m.id}><Td className="font-medium">{m.full_name}{m.user_id === me?.id && <Badge className="ml-1">you</Badge>}</Td><Td>{m.email}</Td>
            <Td>{isOwner && m.is_active ? <Select className="h-8 w-40" value={m.role} onChange={(e) => change.mutate({ id: m.id, role: e.target.value })} aria-label={`Role of ${m.full_name}`}>{ORG_ROLES.map((r) => <option key={r} value={r}>{label(r)}</option>)}</Select> : label(m.role)}</Td>
            <Td>{fmtDate(m.created_at)}</Td><Td>{m.is_active ? <StatusBadge status="active" /> : <StatusBadge status="deactivated" />}</Td>
            <Td>{m.is_active && (isOwner || m.user_id === me?.id) && <Button size="sm" variant="ghost" onClick={() => setRemove(m)}>{m.user_id === me?.id ? "Leave" : "Remove"}</Button>}</Td></tr>))}</tbody></Table>
      </CardBody></Card>
      {isOwner ? (
        <Card><CardHeader title="Invite a member" description="They receive an email link valid for 7 days." /><CardBody className="space-y-4">
          <form className="grid items-end gap-3 sm:grid-cols-[1fr_200px_auto]" onSubmit={(e) => { e.preventDefault(); invite.mutate(); }}>
            <Field label="Email" required htmlFor="ie"><Input id="ie" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
            <Field label="Role" required htmlFor="ir"><Select id="ir" value={role} onChange={(e) => setRole(e.target.value)}>{ORG_ROLES.filter((r) => r !== "owner").map((r) => <option key={r} value={r}>{label(r)}</option>)}</Select></Field>
            <Button type="submit" loading={invite.isPending}>Send invitation</Button>
          </form>
          {invite.error && <Alert tone="red">{errorMessage(invite.error)}</Alert>}
          <ul className="text-xs text-slate-500">{Object.entries(ROLE_HELP).map(([k, v]) => <li key={k}><b>{label(k)}:</b> {v}</li>)}</ul>
          {!!invites.data?.length && <Table><thead><tr><Th>Email</Th><Th>Role</Th><Th>Sent</Th><Th>Status</Th><Th /></tr></thead><tbody>{invites.data.map((i) => {
            const st = i.accepted_at ? "accepted" : i.revoked_at ? "revoked" : new Date(i.expires_at) < new Date() ? "expired" : "pending";
            return <tr key={i.id}><Td>{i.email}</Td><Td>{label(i.role)}</Td><Td>{fmtDate(i.created_at)}</Td><Td><StatusBadge status={st} /></Td><Td>{st === "pending" && <Button size="sm" variant="ghost" onClick={() => revoke.mutate(i.id)}>Revoke</Button>}</Td></tr>;
          })}</tbody></Table>}
        </CardBody></Card>
      ) : <Alert tone="blue">Only owners can invite members or change roles.</Alert>}
      <ConfirmDialog open={!!remove} onOpenChange={(o) => !o && setRemove(null)} title={remove?.user_id === me?.id ? "Leave this organization?" : `Remove ${remove?.full_name}?`} destructive confirmLabel="Confirm" loading={del.isPending} onConfirm={() => remove && del.mutate(remove.id)} />
    </div>
  );
}
