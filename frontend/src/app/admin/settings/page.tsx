"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form";
import { Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { ChangePasswordCard, SessionsCard } from "@/components/common/account-settings";

type Setting = { key: string; description: string; type: "bool" | "int" | "str"; value: boolean | number | string | null; updated_at: string | null };

export default function Page() {
  const r = useQuery({ queryKey: ["admin-settings"], queryFn: () => api.get<Setting[]>("/admin/settings") });
  return (
    <div className="space-y-6">
      <PageHeader title="Settings" />
      <Card><CardHeader title="Platform settings" description="Changes are audit-logged. Unset values use the built-in defaults." /><CardBody className="divide-y divide-slate-100">
        {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data!.map((s) => <SettingRow key={s.key} s={s} />)}
      </CardBody></Card>
      <ChangePasswordCard />
      <SessionsCard />
    </div>
  );
}

function SettingRow({ s }: { s: Setting }) {
  const qc = useQueryClient();
  const [v, setV] = React.useState<string>(s.value == null ? "" : String(s.value));
  const m = useMutation({
    mutationFn: (value: boolean | number | string) => api.put("/admin/settings", { key: s.key, value }),
    onSuccess: () => { toast.success("Setting saved"); qc.invalidateQueries({ queryKey: ["admin-settings"] }); },
  });
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0 flex-1"><p className="font-medium text-slate-900">{label(s.key)}</p><p className="text-sm text-slate-500">{s.description}</p>
        {s.updated_at && <p className="text-xs text-slate-400">Updated {fmtDate(s.updated_at, true)}</p>}</div>
      {s.type === "bool" ? (
        <div className="flex items-center gap-2"><span className="text-sm text-slate-600">{s.value == null ? "Default" : s.value ? "On" : "Off"}</span>
          <Button size="sm" variant={s.value ? "outline" : "default"} loading={m.isPending} onClick={() => m.mutate(!s.value)}>{s.value ? "Turn off" : "Turn on"}</Button></div>
      ) : (
        <div className="flex items-center gap-2">
          <Input className="w-64" type={s.type === "int" ? "number" : "text"} min={0} value={v} onChange={(e) => setV(e.target.value)} aria-label={label(s.key)} />
          <Button size="sm" loading={m.isPending} disabled={s.type === "int" && (v === "" || Number(v) < 0)} onClick={() => m.mutate(s.type === "int" ? Number(v) : v)}>Save</Button>
        </div>
      )}
    </div>
  );
}
