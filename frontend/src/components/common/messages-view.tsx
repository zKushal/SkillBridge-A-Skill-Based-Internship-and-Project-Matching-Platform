"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, Ban, Send } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { cn, fmtDate, timeAgo } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Badge, Card, EmptyState, ErrorState, Spinner } from "@/components/ui/misc";

type Conv = { id: string; subject: string | null; organization: { id: string; name: string; is_verified: boolean }; student: { id: string; full_name: string }; my_side: string; blocked: boolean; blocked_by_me: boolean; last_message: { body: string; at: string; side: string } | null; unread: number };
type Msg = { id: string; body: string; side: string; sender: string; mine: boolean; created_at: string; read: boolean };

export function MessagesView({ orgId, startWith }: { orgId?: string; startWith?: { organizationId?: string; studentId?: string } }) {
  const qc = useQueryClient();
  const convs = useQuery({ queryKey: ["conversations", orgId], queryFn: () => api.get<Conv[]>("/conversations", { organization_id: orgId }), refetchInterval: 20_000 });
  const [active, setActive] = React.useState<string | null>(null);
  const [newOpen, setNewOpen] = React.useState(!!startWith?.organizationId || !!startWith?.studentId);
  React.useEffect(() => { if (!active && convs.data?.length) setActive(convs.data[0].id); }, [convs.data, active]);
  const thread = useQuery({ queryKey: ["messages", active], queryFn: () => api.get<{ conversation: Conv; messages: Msg[] }>(`/conversations/${active}/messages`), enabled: !!active, refetchInterval: 10_000 });
  const [body, setBody] = React.useState("");
  const send = useMutation({ mutationFn: () => api.post(`/messages/${active}`, { body }), onSuccess: () => { setBody(""); qc.invalidateQueries({ queryKey: ["messages", active] }); qc.invalidateQueries({ queryKey: ["conversations"] }); } });
  const block = useMutation({ mutationFn: (b: boolean) => api.post(`/conversations/${active}/block`, undefined, { blocked: b }), onSuccess: () => { toast.success("Updated"); qc.invalidateQueries({ queryKey: ["messages", active] }); qc.invalidateQueries({ queryKey: ["conversations"] }); } });
  const report = useMutation({ mutationFn: () => api.post<{ message: string }>(`/conversations/${active}/report`, { reason: "inappropriate" }), onSuccess: (r) => toast.success(r.message) });
  const conv = thread.data?.conversation;
  const endRef = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => { endRef.current?.scrollIntoView({ block: "end" }); }, [thread.data?.messages.length]);
  return (
    <div>
      <div className="mb-4 flex justify-end"><Button onClick={() => setNewOpen(true)}>New message</Button></div>
      {convs.isLoading ? <Spinner /> : convs.error ? <ErrorState error={convs.error} /> : !convs.data?.length ? (
        <EmptyState title="No conversations yet" description={orgId ? "You can message students who applied to your organization or whose profile is visible to verified organizations." : "You can message an organization after applying to one of its opportunities."} />
      ) : (
        <Card className="grid h-[70vh] grid-cols-1 overflow-hidden md:grid-cols-[300px_1fr]">
          <ul className="overflow-y-auto border-r border-slate-200">{convs.data.map((c) => (
            <li key={c.id}><button onClick={() => setActive(c.id)} className={cn("w-full border-b border-slate-100 px-4 py-3 text-left hover:bg-slate-50", active === c.id && "bg-brand-50")}>
              <div className="flex items-center justify-between gap-2"><span className="truncate font-medium">{orgId ? c.student.full_name : c.organization.name}</span>{c.unread > 0 && <Badge tone="brand">{c.unread}</Badge>}</div>
              {c.subject && <div className="truncate text-xs text-slate-500">{c.subject}</div>}
              {c.last_message && <div className="truncate text-xs text-slate-400">{c.last_message.body} · {timeAgo(c.last_message.at)}</div>}
            </button></li>))}</ul>
          <div className="flex min-h-0 flex-col">
            {conv && (
              <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2">
                <div className="font-medium">{orgId ? conv.student.full_name : <span className="inline-flex items-center gap-1">{conv.organization.name}{conv.organization.is_verified && <BadgeCheck className="h-4 w-4 text-brand-600" />}</span>}</div>
                <div className="flex gap-1">
                  <Button size="sm" variant="ghost" onClick={() => block.mutate(!conv.blocked_by_me)}><Ban />{conv.blocked_by_me ? "Unblock" : "Block"}</Button>
                  <Button size="sm" variant="ghost" onClick={() => report.mutate()}>Report</Button>
                </div>
              </div>
            )}
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {thread.isLoading ? <Spinner /> : thread.data?.messages.map((m) => (
                <div key={m.id} className={cn("max-w-[75%] rounded-lg px-3 py-2 text-sm", m.mine ? "ml-auto bg-brand-600 text-white" : "bg-slate-100 text-slate-800")}>
                  {!m.mine && <div className="mb-0.5 text-xs font-semibold opacity-70">{m.sender}</div>}
                  <div className="whitespace-pre-line break-words">{m.body}</div>
                  <div className={cn("mt-1 text-[10px]", m.mine ? "text-brand-100" : "text-slate-400")}>{fmtDate(m.created_at, true)}{m.mine && m.read ? " · read" : ""}</div>
                </div>))}
              <div ref={endRef} />
            </div>
            {conv?.blocked ? <Alert tone="amber" className="m-3">This conversation is blocked{conv.blocked_by_me ? " by you" : ""}. Messages cannot be sent.</Alert> : active && (
              <form className="flex gap-2 border-t border-slate-200 p-3" onSubmit={(e) => { e.preventDefault(); if (body.trim()) send.mutate(); }}>
                <Textarea rows={2} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Write a message" maxLength={5000} aria-label="Message" />
                <Button type="submit" loading={send.isPending} aria-label="Send"><Send /></Button>
              </form>
            )}
          </div>
        </Card>
      )}
      <NewConversation open={newOpen} onOpenChange={setNewOpen} orgId={orgId} startWith={startWith} onCreated={(id) => { setActive(id); qc.invalidateQueries({ queryKey: ["conversations"] }); }} />
    </div>
  );
}

function NewConversation({ open, onOpenChange, orgId, startWith, onCreated }: { open: boolean; onOpenChange: (o: boolean) => void; orgId?: string; startWith?: { organizationId?: string; studentId?: string }; onCreated: (id: string) => void }) {
  type AppRow = { id: string; opportunity: { title: string; organization: { id: string; name: string } }; student?: { id: string; full_name: string } };
  const apps = useQuery({
    queryKey: ["msg-targets", orgId], enabled: open,
    queryFn: async () => orgId ? (await api.get<{ items: AppRow[] }>(`/organizations/${orgId}/applications`, { page_size: 100 })).items : api.get<AppRow[]>("/applications/mine"),
  });
  const [target, setTarget] = React.useState(orgId ? startWith?.studentId || "" : startWith?.organizationId || "");
  const [subject, setSubject] = React.useState("");
  const [body, setBody] = React.useState("");
  const [err, setErr] = React.useState<string | null>(null);
  const m = useMutation({
    mutationFn: () => api.post<{ id: string }>("/conversations", orgId ? { organization_id: orgId, student_id: target, subject: subject || null, body } : { organization_id: target, subject: subject || null, body }),
    onSuccess: (c) => { toast.success("Message sent"); onOpenChange(false); setBody(""); onCreated(c.id); },
    onError: (e) => setErr(errorMessage(e)),
  });
  const options = new Map<string, string>();
  (apps.data || []).forEach((a) => { if (orgId && a.student) options.set(a.student.id, `${a.student.full_name} — ${a.opportunity.title}`); else if (!orgId) options.set(a.opportunity.organization.id, a.opportunity.organization.name); });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="New message" footer={<Button loading={m.isPending} disabled={!target || !body.trim()} onClick={() => { setErr(null); m.mutate(); }}>Send</Button>}>
      <div className="space-y-4">
        {err && <Alert tone="red">{err}</Alert>}
        <Field label={orgId ? "Candidate" : "Organization"} required hint={orgId ? "Applicants to your opportunities" : "Organizations you applied to"}>
          <Select value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="">Choose…</option>
            {startWith?.studentId && orgId && !options.has(startWith.studentId) && <option value={startWith.studentId}>Selected candidate</option>}
            {[...options.entries()].map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
        </Field>
        <Field label="Subject (optional)"><Input value={subject} onChange={(e) => setSubject(e.target.value)} maxLength={200} /></Field>
        <Field label="Message" required><Textarea value={body} onChange={(e) => setBody(e.target.value)} maxLength={5000} /></Field>
      </div>
    </Dialog>
  );
}
