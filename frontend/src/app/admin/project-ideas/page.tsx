"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { DIFFICULTIES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Badge, Card, EmptyState, ErrorState, PageHeader, Spinner, Table, Td, Th } from "@/components/ui/misc";

type Idea = {
  id: string; title: string; problem_statement: string; description: string; domain: string; difficulty: string; technologies: string[]; required_skills: string[];
  objectives: string[]; modules: string[]; development_steps: string[]; expected_outcome: string; skills_learned: string[]; career_objectives: string[]; is_published: boolean;
};
const LISTS = [["technologies", "Technologies"], ["required_skills", "Required skills"], ["skills_learned", "Skills learned"], ["objectives", "Objectives"], ["modules", "Modules"], ["steps", "Development steps"], ["career_objectives", "Career objectives"]] as const;
type Form = { title: string; problem_statement: string; description: string; domain: string; difficulty: string; expected_outcome: string; is_published: boolean } & Record<(typeof LISTS)[number][0], string>;

const toForm = (i?: Idea): Form => ({
  title: i?.title || "", problem_statement: i?.problem_statement || "", description: i?.description || "", domain: i?.domain || "", difficulty: i?.difficulty || "beginner",
  expected_outcome: i?.expected_outcome || "", is_published: i?.is_published ?? true,
  technologies: (i?.technologies || []).join("\n"), required_skills: (i?.required_skills || []).join("\n"), skills_learned: (i?.skills_learned || []).join("\n"),
  objectives: (i?.objectives || []).join("\n"), modules: (i?.modules || []).join("\n"), steps: (i?.development_steps || []).join("\n"), career_objectives: (i?.career_objectives || []).join("\n"),
});

export default function Page() {
  const qc = useQueryClient();
  const [edit, setEdit] = React.useState<Idea | "new" | null>(null);
  const [del, setDel] = React.useState<Idea | null>(null);
  const r = useQuery({ queryKey: ["admin-ideas"], queryFn: () => api.get<Idea[]>("/admin/project-ideas") });
  const rm = useMutation({ mutationFn: (id: string) => api.del(`/admin/project-ideas/${id}`), onSuccess: () => { toast.success("Idea unpublished"); setDel(null); qc.invalidateQueries({ queryKey: ["admin-ideas"] }); } });
  return (
    <div>
      <PageHeader title="Project ideas directory" description="Curated ideas used by the project idea generator and skill-gap recommendations." actions={<Button onClick={() => setEdit("new")}>Add idea</Button>} />
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? (
        <Card><Table><thead><tr><Th>Title</Th><Th>Domain</Th><Th>Difficulty</Th><Th>Skills</Th><Th>State</Th><Th /></tr></thead><tbody>{r.data.map((i) => (
          <tr key={i.id}><Td className="font-medium">{i.title}</Td><Td>{i.domain}</Td><Td>{label(i.difficulty)}</Td><Td className="max-w-xs text-xs">{i.required_skills.join(", ")}</Td>
            <Td>{i.is_published ? <Badge tone="green">published</Badge> : <Badge>hidden</Badge>}</Td>
            <Td><div className="flex gap-1"><Button size="sm" variant="ghost" onClick={() => setEdit(i)}>Edit</Button>{i.is_published && <Button size="sm" variant="ghost" onClick={() => setDel(i)}>Unpublish</Button>}</div></Td></tr>))}</tbody></Table></Card>
      ) : <EmptyState title="No curated ideas" />}
      {edit && <IdeaDialog idea={edit === "new" ? undefined : edit} onClose={() => setEdit(null)} />}
      <ConfirmDialog open={!!del} onOpenChange={(o) => !o && setDel(null)} title="Unpublish this idea?" description="Students who already saved it keep their copy." confirmLabel="Unpublish" loading={rm.isPending} onConfirm={() => del && rm.mutate(del.id)} />
    </div>
  );
}

function IdeaDialog({ idea, onClose }: { idea?: Idea; onClose: () => void }) {
  const qc = useQueryClient();
  const [v, setV] = React.useState<Form>(toForm(idea));
  const lines = (s: string) => s.split("\n").map((x) => x.trim()).filter(Boolean);
  const m = useMutation({
    mutationFn: () => {
      const body = { title: v.title, problem_statement: v.problem_statement, description: v.description, domain: v.domain, difficulty: v.difficulty, expected_outcome: v.expected_outcome, is_published: v.is_published,
        technologies: lines(v.technologies), required_skills: lines(v.required_skills), skills_learned: lines(v.skills_learned), objectives: lines(v.objectives), modules: lines(v.modules), steps: lines(v.steps), career_objectives: lines(v.career_objectives) };
      return idea ? api.put(`/admin/project-ideas/${idea.id}`, body) : api.post("/admin/project-ideas", body);
    },
    onSuccess: () => { toast.success("Idea saved"); qc.invalidateQueries({ queryKey: ["admin-ideas"] }); onClose(); },
  });
  const set = (k: keyof Form, x: string | boolean) => setV({ ...v, [k]: x });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={idea ? "Edit idea" : "Add idea"} wide footer={<Button loading={m.isPending} onClick={() => m.mutate()}>Save</Button>}>
      <div className="grid max-h-[65vh] gap-3 overflow-y-auto pr-1 sm:grid-cols-2">
        {m.error && <Alert tone="red" className="sm:col-span-2">{errorMessage(m.error)}</Alert>}
        <Field label="Title" required><Input value={v.title} onChange={(e) => set("title", e.target.value)} /></Field>
        <Field label="Domain" required><Input value={v.domain} onChange={(e) => set("domain", e.target.value)} placeholder="web, data, mobile…" /></Field>
        <Field label="Difficulty"><Select value={v.difficulty} onChange={(e) => set("difficulty", e.target.value)}>{DIFFICULTIES.map((d) => <option key={d} value={d}>{label(d)}</option>)}</Select></Field>
        <Checkbox label="Published" checked={v.is_published} onChange={(e) => set("is_published", e.target.checked)} />
        <Field label="Problem statement" required className="sm:col-span-2"><Textarea rows={2} value={v.problem_statement} onChange={(e) => set("problem_statement", e.target.value)} /></Field>
        <Field label="Description" required className="sm:col-span-2"><Textarea rows={3} value={v.description} onChange={(e) => set("description", e.target.value)} /></Field>
        <Field label="Expected outcome" required className="sm:col-span-2"><Textarea rows={2} value={v.expected_outcome} onChange={(e) => set("expected_outcome", e.target.value)} /></Field>
        {LISTS.map(([k, l]) => <Field key={k} label={`${l} (one per line)`}><Textarea rows={3} value={v[k]} onChange={(e) => set(k, e.target.value)} /></Field>)}
      </div>
    </Dialog>
  );
}
