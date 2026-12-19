"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { PROFICIENCIES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Field, Input, Select } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Spinner, Table, Td, Th } from "@/components/ui/misc";
import { SkillAutocomplete } from "@/components/common/skill-autocomplete";

type US = { id: string; skill_id: string; name: string; category: string | null; entered_name: string | null; proficiency: string; years_experience: number | null; source: string; notes: string | null; evidence: string[]; resolution?: string | null };

const RES_TEXT: Record<string, string> = { exact: "", alias: "Recognised alias", variant: "Recognised spelling", compact: "Recognised spelling", fuzzy: "Closest match", new: "New skill, pending admin review" };

export default function SkillsPage() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["my-skills"], queryFn: () => api.get<US[]>("/skills/me") });
  const [name, setName] = React.useState("");
  const [prof, setProf] = React.useState("intermediate");
  const [years, setYears] = React.useState("");
  const [msg, setMsg] = React.useState<{ tone: "green" | "red" | "amber"; text: string } | null>(null);
  const inv = () => { qc.invalidateQueries({ queryKey: ["my-skills"] }); qc.invalidateQueries({ queryKey: ["student-analytics"] }); qc.invalidateQueries({ queryKey: ["recommendations"] }); };
  const add = useMutation({
    mutationFn: () => api.post<US>("/skills/me", { name, proficiency: prof, years_experience: years ? Number(years) : null }),
    onSuccess: (s) => {
      const note = s.resolution && RES_TEXT[s.resolution];
      setMsg({ tone: s.resolution === "new" ? "amber" : "green", text: `Added ${s.name}${s.entered_name && s.entered_name !== s.name ? ` (you typed “${s.entered_name}”)` : ""}.${note ? " " + note + "." : ""}` });
      setName(""); setYears(""); inv();
    },
    onError: (e) => setMsg({ tone: "red", text: errorMessage(e) }),
  });
  const upd = useMutation({ mutationFn: (x: { id: string; proficiency?: string; years_experience?: number | null }) => api.patch(`/skills/me/${x.id}`, x), onSuccess: () => { toast.success("Updated"); inv(); } });
  const del = useMutation({ mutationFn: (id: string) => api.del(`/skills/me/${id}`), onSuccess: () => { toast.success("Removed"); inv(); } });
  return (
    <div className="space-y-6">
      <PageHeader title="My skills" description="Skills drive your matches. Add evidence through projects, experience or certifications to strengthen them." />
      <Card>
        <CardHeader title="Add a skill" description="Aliases and common spellings are recognised (e.g. JS → JavaScript, React.js → React)." />
        <CardBody>
          <form className="grid items-end gap-3 sm:grid-cols-[1fr_180px_120px_auto]" onSubmit={(e) => { e.preventDefault(); if (name.trim()) { setMsg(null); add.mutate(); } }}>
            <Field label="Skill" htmlFor="skill-name"><SkillAutocomplete id="skill-name" value={name} onChange={setName} /></Field>
            <Field label="Proficiency" htmlFor="prof"><Select id="prof" value={prof} onChange={(e) => setProf(e.target.value)}>{PROFICIENCIES.map((p) => <option key={p} value={p}>{label(p)}</option>)}</Select></Field>
            <Field label="Years" htmlFor="years"><Input id="years" type="number" min={0} max={50} step={0.5} value={years} onChange={(e) => setYears(e.target.value)} /></Field>
            <Button type="submit" loading={add.isPending}>Add skill</Button>
          </form>
          {msg && <Alert tone={msg.tone} className="mt-3">{msg.text}</Alert>}
        </CardBody>
      </Card>
      <Card>
        <CardHeader title={`Your skills (${list.data?.length ?? 0})`} />
        <CardBody>
          {list.isLoading ? <Spinner /> : list.error ? <ErrorState error={list.error} /> : list.data?.length ? (
            <Table><thead><tr><Th>Skill</Th><Th>Category</Th><Th>Proficiency</Th><Th>Years</Th><Th>Evidence</Th><Th>Source</Th><Th /></tr></thead>
              <tbody>{list.data.map((s) => (
                <tr key={s.id}>
                  <Td className="font-medium">{s.name}{s.entered_name && s.entered_name.toLowerCase() !== s.name.toLowerCase() && <div className="text-xs text-slate-400">entered as “{s.entered_name}”</div>}</Td>
                  <Td>{s.category || "—"}</Td>
                  <Td><Select className="h-8 w-36" value={s.proficiency} onChange={(e) => upd.mutate({ id: s.id, proficiency: e.target.value })} aria-label={`Proficiency for ${s.name}`}>{PROFICIENCIES.map((p) => <option key={p} value={p}>{label(p)}</option>)}</Select></Td>
                  <Td><Input className="h-8 w-20" type="number" min={0} max={50} step={0.5} defaultValue={s.years_experience ?? ""} aria-label={`Years for ${s.name}`}
                    onBlur={(e) => { const v = e.target.value === "" ? null : Number(e.target.value); if (v !== s.years_experience) upd.mutate({ id: s.id, years_experience: v }); }} /></Td>
                  <Td>{s.evidence.length ? <ul className="text-xs text-slate-600">{s.evidence.map((x) => <li key={x}>{x}</li>)}</ul> : <Badge tone="amber">self-reported</Badge>}</Td>
                  <Td>{s.source === "experience" ? <Badge tone="brand">From experience</Badge> : <Badge>{label(s.source)}</Badge>}</Td>
                  <Td><Button size="icon" variant="ghost" aria-label={`Remove ${s.name}`} onClick={() => del.mutate(s.id)}><Trash2 /></Button></Td>
                </tr>))}</tbody>
            </Table>
          ) : <EmptyState title="No skills yet" description="Add at least 3 skills to start receiving matches." />}
        </CardBody>
      </Card>
    </div>
  );
}
