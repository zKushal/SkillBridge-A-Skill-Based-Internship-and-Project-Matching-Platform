"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorMessage } from "@/lib/api";
import { fmtDate, label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input } from "@/components/ui/form";
import { Alert, Card, CardBody, CardHeader, ErrorState, KV, PageHeader, Spinner, StatCard, Table, Td, Th } from "@/components/ui/misc";

const WEIGHTS = [["required_weight", "Required skills"], ["preferred_weight", "Preferred skills"], ["proficiency_weight", "Proficiency level"], ["education_weight", "Education / experience"], ["preference_weight", "Location, type & availability"]] as const;
const OTHER = [["related_credit", "Related-skill credit (0–1)", 0.05], ["semantic_credit", "Semantic-similarity credit (0–1)", 0.05], ["semantic_threshold", "Semantic similarity threshold", 0.01], ["notify_min_score", "Minimum score for match notifications", 1]] as const;
type Cfg = Record<string, number> & { id?: string; created_at?: string; is_active?: boolean };
type Config = { active: Cfg; history: Cfg[] };
type Stats = { distribution: { range: string; count: number }[]; average_score: number | null; total: number; ineligible: number; semantic_used: number; by_algorithm_version: Record<string, number>; notifications: Record<string, number>; model: AiStatus };
type AiStatus = { model: string; status: string; error: string | null; enabled: boolean; fallback: string | null; loaded_in_api?: boolean };

export default function Page() {
  return <div className="space-y-6"><PageHeader title="Matching & AI" description="Hybrid, explainable matching. Scores are advisory and never use protected characteristics." /><ConfigCard /><StatsCard /></div>;
}

function ConfigCard() {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["admin-match-cfg"], queryFn: () => api.get<Config>("/admin/matching/config") });
  const [v, setV] = React.useState<Record<string, string>>({});
  const [recompute, setRecompute] = React.useState(true);
  React.useEffect(() => { if (r.data) setV(Object.fromEntries([...WEIGHTS, ...OTHER].map(([k]) => [k, String(r.data!.active[k])]))); }, [r.data]);
  const sum = WEIGHTS.reduce((s, [k]) => s + (Number(v[k]) || 0), 0);
  const save = useMutation({
    mutationFn: () => api.put<Config>("/admin/matching/config", { ...Object.fromEntries(Object.entries(v).map(([k, x]) => [k, Number(x)])), recompute }),
    onSuccess: () => { toast.success(recompute ? "Weights saved; recalculation queued" : "Weights saved"); qc.invalidateQueries({ queryKey: ["admin-match-cfg"] }); },
  });
  const recalc = useMutation({ mutationFn: () => api.post("/admin/matching/recompute"), onSuccess: () => toast.success("Recalculation queued") });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  return (
    <Card>
      <CardHeader title="Scoring weights" description="Weights must add up to 100. Required skills must stay at least 30. Unknown criteria are marked N/A and their weight is redistributed." action={<Button variant="outline" loading={recalc.isPending} onClick={() => recalc.mutate()}>Recalculate all matches</Button>} />
      <CardBody className="space-y-4">
        {save.error && <Alert tone="red">{errorMessage(save.error)}</Alert>}
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">{WEIGHTS.map(([k, l]) => <Field key={k} label={l}><Input type="number" min={0} max={100} step={1} value={v[k] ?? ""} onChange={(e) => setV({ ...v, [k]: e.target.value })} /></Field>)}</div>
        <p className={sum === 100 ? "text-sm text-emerald-700" : "text-sm text-red-600"}>Total: {sum} / 100</p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{OTHER.map(([k, l, step]) => <Field key={k} label={l}><Input type="number" step={step} value={v[k] ?? ""} onChange={(e) => setV({ ...v, [k]: e.target.value })} /></Field>)}</div>
        <div className="flex items-center justify-between gap-3">
          <Checkbox label="Recalculate existing matches after saving" checked={recompute} onChange={(e) => setRecompute(e.target.checked)} />
          <Button disabled={Math.abs(sum - 100) > 0.01} loading={save.isPending} onClick={() => save.mutate()}>Save weights</Button>
        </div>
        <details className="text-sm"><summary className="cursor-pointer text-slate-600">Previous configurations</summary>
          <Table><thead><tr><Th>Saved</Th>{WEIGHTS.map(([k, l]) => <Th key={k}>{l}</Th>)}<Th>Active</Th></tr></thead><tbody>{r.data!.history.map((h) => (
            <tr key={h.id}><Td>{h.created_at ? fmtDate(h.created_at, true) : "—"}</Td>{WEIGHTS.map(([k]) => <Td key={k}>{h[k]}</Td>)}<Td>{h.is_active ? "Yes" : ""}</Td></tr>))}</tbody></Table>
        </details>
      </CardBody>
    </Card>
  );
}

function StatsCard() {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["admin-match-stats"], queryFn: () => api.get<Stats>("/admin/matching/stats") });
  const retry = useMutation({ mutationFn: () => api.post<AiStatus>("/admin/ai/retry"), onSuccess: (s) => { toast.message(`Model status: ${label(s.status)}`); qc.invalidateQueries({ queryKey: ["admin-match-stats"] }); } });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  const d = r.data!;
  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Match results" value={d.total} />
        <StatCard label="Average score" value={d.average_score != null ? `${d.average_score}%` : "—"} />
        <StatCard label="Hard-eligibility failures" value={d.ineligible} />
        <StatCard label="Used semantic similarity" value={d.semantic_used} />
      </div>
      <Card><CardHeader title="Score distribution" /><CardBody className="h-64">
        <ResponsiveContainer><BarChart data={d.distribution}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="range" fontSize={11} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><Bar dataKey="count" fill="#1d5ef1" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
      </CardBody></Card>
      <Card><CardHeader title="Semantic model" action={<Button variant="outline" loading={retry.isPending} onClick={() => retry.mutate()}>Retry loading model</Button>} /><CardBody className="space-y-3">
        {d.model.status !== "ready" && <Alert tone="amber">The semantic model is not loaded. Matching still works with exact, alias and related-skill matching; semantic credit is simply not applied.{d.model.error ? ` Last error: ${d.model.error}` : ""}</Alert>}
        <KV items={[["Model", d.model.model], ["Status", label(d.model.status)], ["Enabled", d.model.enabled ? "Yes" : "No"], ["Fallback", d.model.fallback || "—"],
          ["Results by algorithm version", Object.entries(d.by_algorithm_version).map(([k, n]) => `${k}: ${n}`).join(", ") || "—"],
          ["Match notifications", Object.entries(d.notifications).map(([k, n]) => `${k}: ${n}`).join(", ") || "none"]]} />
      </CardBody></Card>
    </>
  );
}
