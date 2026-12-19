"use client";
import * as React from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { fmtDate, label, passwordProblems } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, PasswordInput, Select } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, Spinner, Table, Td, Th } from "@/components/ui/misc";

export function ChangePasswordCard() {
  const [cur, setCur] = React.useState(""); const [pw, setPw] = React.useState(""); const [pw2, setPw2] = React.useState("");
  const [msg, setMsg] = React.useState<{ ok: boolean; t: string } | null>(null);
  const problems = pw ? passwordProblems(pw) : [];
  const m = useMutation({
    mutationFn: () => api.post<{ message: string }>("/auth/change-password", { current_password: cur, password: pw, confirm_password: pw2 }),
    onSuccess: (r) => { setMsg({ ok: true, t: r.message + " Other sessions were signed out." }); setCur(""); setPw(""); setPw2(""); },
    onError: (e) => setMsg({ ok: false, t: errorMessage(e) }),
  });
  return (
    <Card><CardHeader title="Change password" /><CardBody>
      <form className="grid gap-4 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); setMsg(null); if (!problems.length && pw === pw2) m.mutate(); }}>
        <Field label="Current password" required htmlFor="cp"><PasswordInput id="cp" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} /></Field>
        <Field label="New password" required htmlFor="np" error={problems.length ? `Needs ${problems.join(" and ")}` : undefined}><PasswordInput id="np" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
        <Field label="Confirm new password" required htmlFor="np2" error={pw2 && pw2 !== pw ? "Passwords do not match" : undefined}><PasswordInput id="np2" autoComplete="new-password" value={pw2} onChange={(e) => setPw2(e.target.value)} /></Field>
        <div className="sm:col-span-3 flex items-center justify-between gap-3">{msg ? <Alert tone={msg.ok ? "green" : "red"} className="flex-1">{msg.t}</Alert> : <span />}<Button type="submit" loading={m.isPending}>Update password</Button></div>
      </form>
    </CardBody></Card>
  );
}

type Sess = { id: string; created_at: string; last_seen_at: string; expires_at: string; ip_address: string | null; user_agent: string | null; current?: boolean };
type LH = { id: string; created_at: string; success: boolean; ip_address: string | null; user_agent: string | null; reason?: string | null };

export function SessionsCard() {
  const qc = useQueryClient();
  const s = useQuery({ queryKey: ["sessions"], queryFn: () => api.get<Sess[]>("/auth/sessions") });
  const h = useQuery({ queryKey: ["login-history"], queryFn: () => api.get<LH[]>("/auth/login-history") });
  const revoke = useMutation({ mutationFn: (id: string) => api.del(`/auth/sessions/${id}`), onSuccess: () => { toast.success("Session signed out"); qc.invalidateQueries({ queryKey: ["sessions"] }); } });
  return (
    <Card><CardHeader title="Active sessions and login history" /><CardBody className="space-y-6">
      {s.isLoading ? <Spinner /> : (
        <Table><thead><tr><Th>Device</Th><Th>IP</Th><Th>Last active</Th><Th>Expires</Th><Th /></tr></thead><tbody>{s.data?.map((x) => (
          <tr key={x.id}><Td className="max-w-xs truncate">{x.user_agent || "Unknown"} {x.current && <Badge tone="green">this device</Badge>}</Td><Td>{x.ip_address || "—"}</Td><Td>{fmtDate(x.last_seen_at, true)}</Td><Td>{fmtDate(x.expires_at)}</Td>
            <Td>{!x.current && <Button size="sm" variant="outline" onClick={() => revoke.mutate(x.id)}>Sign out</Button>}</Td></tr>))}</tbody></Table>
      )}
      <div><h3 className="mb-2 text-sm font-semibold">Recent logins</h3>
        {h.isLoading ? <Spinner /> : <Table><thead><tr><Th>When</Th><Th>Result</Th><Th>IP</Th><Th>Device</Th></tr></thead><tbody>{h.data?.slice(0, 15).map((x) => (
          <tr key={x.id}><Td>{fmtDate(x.created_at, true)}</Td><Td>{x.success ? <Badge tone="green">success</Badge> : <Badge tone="red">{x.reason ? label(x.reason) : "failed"}</Badge>}</Td><Td>{x.ip_address || "—"}</Td><Td className="max-w-xs truncate">{x.user_agent || "—"}</Td></tr>))}</tbody></Table>}
      </div>
    </CardBody></Card>
  );
}

type Prefs = { email_enabled: boolean; match_alerts_enabled: boolean; min_match_score: number; frequency: string; internship_alerts: boolean; job_alerts: boolean; project_alerts: boolean; application_updates: boolean; message_alerts: boolean; deadline_reminders: boolean };

export function NotificationPrefsCard({ student }: { student?: boolean }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["notif-prefs"], queryFn: () => api.get<Prefs>("/notifications/preferences") });
  const [v, setV] = React.useState<Prefs | null>(null);
  React.useEffect(() => { if (q.data) setV(q.data); }, [q.data]);
  const m = useMutation({ mutationFn: () => api.put("/notifications/preferences", v), onSuccess: () => { toast.success("Preferences saved"); qc.invalidateQueries({ queryKey: ["notif-prefs"] }); } });
  if (!v) return <Spinner />;
  const c = (k: keyof Prefs, l: string) => <Checkbox checked={Boolean(v[k])} onChange={(e) => setV({ ...v, [k]: e.target.checked })} label={l} />;
  return (
    <Card><CardHeader title="Email and notification preferences" /><CardBody className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        {c("email_enabled", "Send me emails")}{c("application_updates", "Application updates")}{c("message_alerts", "New messages")}
        {student && <>{c("match_alerts_enabled", "New match alerts")}{c("deadline_reminders", "Deadline reminders for saved opportunities")}
          {c("internship_alerts", "Internship alerts")}{c("job_alerts", "Job alerts")}{c("project_alerts", "Project alerts")}</>}
      </div>
      {student && <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Only alert me for matches of at least" htmlFor="ms"><Select id="ms" value={v.min_match_score} onChange={(e) => setV({ ...v, min_match_score: Number(e.target.value) })}>{[40, 50, 60, 70, 80, 90].map((x) => <option key={x} value={x}>{x}%</option>)}</Select></Field>
        <Field label="Match email frequency" htmlFor="fq"><Select id="fq" value={v.frequency} onChange={(e) => setV({ ...v, frequency: e.target.value })}><option value="instant">Instant</option><option value="daily">Daily digest</option><option value="weekly">Weekly digest</option></Select></Field>
      </div>}
      <div className="flex justify-end"><Button loading={m.isPending} onClick={() => m.mutate()}>Save preferences</Button></div>
    </CardBody></Card>
  );
}

export function DeactivateCard() {
  const router = useRouter();
  const qc = useQueryClient();
  const [open, setOpen] = React.useState(false);
  const [pw, setPw] = React.useState("");
  const m = useMutation({ mutationFn: () => api.post("/auth/deactivate", { password: pw }), onSuccess: () => { qc.clear(); toast.success("Account deactivated"); router.push("/"); } });
  return (
    <Card><CardHeader title="Deactivate account" description="Your profile is hidden and you are signed out everywhere. Contact support to reactivate or request deletion." /><CardBody>
      <Button variant="destructive" onClick={() => setOpen(true)}>Deactivate my account</Button>
      <ConfirmDialog open={open} onOpenChange={setOpen} title="Deactivate your account?" destructive confirmLabel="Deactivate" loading={m.isPending} onConfirm={() => m.mutate()}>
        <Field label="Confirm with your password" required htmlFor="dp"><PasswordInput id="dp" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
      </ConfirmDialog>
    </CardBody></Card>
  );
}
