"use client";
import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Checkbox, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Pagination, Spinner } from "@/components/ui/misc";

type N = { id: string; category: string; title: string; body: string | null; link: string | null; read: boolean; created_at: string };

export function NotificationsView() {
  const qc = useQueryClient();
  const [page, setPage] = React.useState(1);
  const [unread, setUnread] = React.useState(false);
  const [category, setCategory] = React.useState("");
  const r = useQuery({ queryKey: ["notifications", page, unread, category], queryFn: () => api.get<Paged<N>>("/notifications", { page, page_size: 20, unread: unread || undefined, category }) });
  const inv = () => qc.invalidateQueries({ queryKey: ["notifications"] });
  const read = useMutation({ mutationFn: (id: string) => api.post(`/notifications/${id}/read`), onSuccess: inv });
  const all = useMutation({ mutationFn: () => api.post("/notifications/read-all"), onSuccess: inv });
  return (
    <div>
      <PageHeader title="Notifications" actions={<Button variant="outline" loading={all.isPending} onClick={() => all.mutate()}>Mark all as read</Button>} />
      <div className="mb-4 flex flex-wrap items-center gap-4">
        <Select className="w-48" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} aria-label="Category">
          <option value="">All categories</option>{["match", "application", "interview", "organization", "message", "project", "deadline", "system"].map((c) => <option key={c} value={c}>{c}</option>)}
        </Select>
        <Checkbox checked={unread} onChange={(e) => { setUnread(e.target.checked); setPage(1); }} label="Unread only" />
      </div>
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.items.length ? (
        <Card><ul className="divide-y divide-slate-100">{r.data.items.map((n) => (
          <li key={n.id} className={cn("flex items-start justify-between gap-3 px-4 py-3", !n.read && "bg-brand-50/50")}>
            <div className="min-w-0">
              <div className="flex items-center gap-2"><Badge>{n.category}</Badge><span className={cn("text-sm", !n.read && "font-semibold")}>{n.title}</span></div>
              {n.body && <p className="mt-0.5 text-sm text-slate-600">{n.body}</p>}
              <p className="mt-0.5 text-xs text-slate-400">{timeAgo(n.created_at)}</p>
            </div>
            <div className="flex shrink-0 gap-2">
              {n.link && <Button size="sm" variant="outline" asChild><Link href={n.link} onClick={() => !n.read && read.mutate(n.id)}>Open</Link></Button>}
              {!n.read && <Button size="sm" variant="ghost" onClick={() => read.mutate(n.id)}>Mark read</Button>}
            </div>
          </li>))}</ul></Card>
      ) : <EmptyState title="No notifications" />}
      {r.data && <Pagination page={page} pageSize={20} total={r.data.total} onPage={setPage} />}
    </div>
  );
}
