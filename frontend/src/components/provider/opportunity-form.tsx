"use client";
import * as React from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Plus, Sparkles, Trash2, Wand2 } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import type { OpportunityFull } from "@/lib/types";
import { COMPENSATIONS, EDUCATION_LEVELS, EXPERIENCE_LEVELS, OPPORTUNITY_TYPES, PAY_FREQUENCIES, PROFICIENCIES, WORK_ARRANGEMENTS } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { CountrySelect } from "@/components/ui/country-phone";
import { Alert, Badge, Card, CardBody, CardHeader } from "@/components/ui/misc";
import { SkillAutocomplete } from "@/components/common/skill-autocomplete";

type SkillRow = { name: string; kind: "required" | "preferred"; importance: number; min_proficiency: string; is_mandatory: boolean; source?: string };
type QRow = { question: string; question_type: string; is_required: boolean; options: string };
type Extract = { required_skills: { skill_id: string; name: string; matched_text?: string }[]; preferred_skills: { skill_id: string; name: string }[]; min_education: string | null; education_evidence: string[]; years_experience: number | null; experience_level: string | null; note: string };
type Suggestion = { field: string; issue: string; suggestion: string };

const toLocal = (iso?: string | null) => (iso ? new Date(iso).toISOString().slice(0, 16) : "");

export function OpportunityForm({ orgId, initial, onSaved }: { orgId: string; initial?: OpportunityFull; onSaved: (o: OpportunityFull) => void }) {
  const cats = useQuery({ queryKey: ["opp-categories"], queryFn: () => api.get<{ id: string; name: string }[]>("/opportunity-categories") });
  const [v, setV] = React.useState<Record<string, string | boolean>>(() => ({
    title: initial?.title || "", opportunity_type: initial?.opportunity_type || "internship", category_id: initial?.category_id || "",
    short_description: initial?.short_description || "", description: initial?.description || "", responsibilities: initial?.responsibilities || "",
    requirements: initial?.requirements || "", min_education: initial?.min_education || "", preferred_education: initial?.preferred_education || "",
    education_mandatory: initial?.education_mandatory || false, required_degree_field: initial?.required_degree_field || "",
    experience_level: initial?.experience_level || "entry", mandatory_certifications: (initial?.mandatory_certifications || []).join(", "),
    work_authorization_country: initial?.work_authorization_country || "", onsite_availability_required: initial?.onsite_availability_required || false,
    vacancies: String(initial?.vacancies ?? 1), compensation: initial?.compensation || "paid", compensation_min: initial?.compensation_min?.toString() || "",
    compensation_max: initial?.compensation_max?.toString() || "", currency: initial?.currency || "NPR", pay_frequency: initial?.pay_frequency || "monthly",
    duration: initial?.duration || "", duration_months: initial?.duration_months?.toString() || "", work_arrangement: initial?.work_arrangement || "onsite",
    location: initial?.location || "", country: initial?.country || "", city: initial?.city || "", working_hours: initial?.working_hours || "",
    start_date: initial?.start_date || "", application_deadline: toLocal(initial?.application_deadline), application_instructions: initial?.application_instructions || "",
    contact_person: initial?.contact_person || "", contact_email: initial?.contact_email || "",
  }));
  const [skills, setSkills] = React.useState<SkillRow[]>(() => initial?.skills.map((s) => ({ name: s.name, kind: s.kind, importance: s.importance, min_proficiency: s.min_proficiency || "", is_mandatory: s.is_mandatory })) || []);
  const [questions, setQuestions] = React.useState<QRow[]>(() => initial?.questions.map((q) => ({ question: q.question, question_type: q.question_type, is_required: q.is_required, options: q.options.join(", ") })) || []);
  const [err, setErr] = React.useState<string | null>(null);
  const [extract, setExtract] = React.useState<Extract | null>(null);
  const [tips, setTips] = React.useState<Suggestion[] | null>(null);
  const set = (k: string, x: string | boolean) => setV((s) => ({ ...s, [k]: x }));

  const body = () => {
    const n = (k: string) => (v[k] === "" ? null : v[k]);
    return {
      title: v.title, opportunity_type: v.opportunity_type, category_id: n("category_id"), short_description: v.short_description, description: v.description,
      responsibilities: n("responsibilities"), requirements: n("requirements"), min_education: n("min_education"), preferred_education: n("preferred_education"),
      education_mandatory: v.education_mandatory, required_degree_field: n("required_degree_field"), experience_level: v.experience_level,
      mandatory_certifications: String(v.mandatory_certifications).split(",").map((s) => s.trim()).filter(Boolean),
      work_authorization_country: n("work_authorization_country"), onsite_availability_required: v.onsite_availability_required, vacancies: Number(v.vacancies || 1),
      compensation: v.compensation, compensation_min: v.compensation_min === "" ? null : Number(v.compensation_min), compensation_max: v.compensation_max === "" ? null : Number(v.compensation_max),
      currency: n("currency"), pay_frequency: v.compensation === "unpaid" ? null : n("pay_frequency"), duration: n("duration"), duration_months: v.duration_months === "" ? null : Number(v.duration_months),
      work_arrangement: v.work_arrangement, location: n("location"), country: n("country"), city: n("city"), working_hours: n("working_hours"), start_date: n("start_date"),
      application_deadline: v.application_deadline ? new Date(String(v.application_deadline)).toISOString() : null,
      application_instructions: n("application_instructions"), contact_person: n("contact_person"), contact_email: n("contact_email"),
      skills: skills.filter((s) => s.name.trim()).map((s) => ({ name: s.name.trim(), kind: s.kind, importance: s.importance, min_proficiency: s.min_proficiency || null, is_mandatory: s.kind === "required" && s.is_mandatory, source: s.source || "manual" })),
      questions: questions.filter((q) => q.question.trim()).map((q) => ({ question: q.question, question_type: q.question_type, is_required: q.is_required, options: q.question_type === "single_choice" ? q.options.split(",").map((x) => x.trim()).filter(Boolean) : [] })),
    };
  };
  const save = useMutation({
    mutationFn: () => initial ? api.put<OpportunityFull>(`/organizations/${orgId}/opportunities/${initial.id}`, body()) : api.post<OpportunityFull>(`/organizations/${orgId}/opportunities`, body()),
    onSuccess: (o) => { toast.success(initial ? "Saved" : "Draft created"); onSaved(o); },
    onError: (e) => { setErr(errorMessage(e)); window.scrollTo({ top: 0, behavior: "smooth" }); },
  });
  const ext = useMutation({ mutationFn: () => api.post<Extract>(`/organizations/${orgId}/opportunity-tools/extract-skills`, { title: v.title, description: v.description, requirements: v.requirements || null }), onSuccess: setExtract });
  const assist = useMutation({ mutationFn: () => api.post<{ suggestions: Suggestion[] }>(`/organizations/${orgId}/opportunity-tools/assistant`, { title: v.title, description: v.description, requirements: v.requirements || null, responsibilities: v.responsibilities || null, required_count: skills.filter((s) => s.kind === "required").length }), onSuccess: (r) => setTips(r.suggestions) });

  const addSuggested = (names: string[], kind: "required" | "preferred") => {
    const have = new Set(skills.map((s) => s.name.toLowerCase()));
    setSkills([...skills, ...names.filter((n) => !have.has(n.toLowerCase())).map((name) => ({ name, kind, importance: kind === "required" ? 4 : 2, min_proficiency: "", is_mandatory: false, source: "ai_confirmed" }))]);
  };
  const t = (k: string, l: string, p: React.InputHTMLAttributes<HTMLInputElement> = {}, req = false) => <Field label={l} htmlFor={k} required={req}><Input id={k} value={String(v[k] ?? "")} onChange={(e) => set(k, e.target.value)} {...p} /></Field>;
  const needsLocation = v.work_arrangement !== "remote";
  const paid = v.compensation !== "unpaid" && (v.compensation_min !== "" || v.compensation_max !== "");
  const sel = (k: string, l: string, opts: string[], blank = false, req = false) => <Field label={l} htmlFor={k} required={req}><Select id={k} value={String(v[k] ?? "")} onChange={(e) => set(k, e.target.value)}>{blank && <option value="">—</option>}{opts.map((o) => <option key={o} value={o}>{label(o)}</option>)}</Select></Field>;

  return (
    <form className="space-y-6" onSubmit={(e) => {
      e.preventDefault(); setErr(null);
      if (needsLocation && !v.country) { setErr("Select a country for on-site and hybrid opportunities"); window.scrollTo({ top: 0, behavior: "smooth" }); return; }
      save.mutate();
    }}>
      {err && <Alert tone="red" title="Could not save">{err}</Alert>}
      <Card><CardHeader title="Basics" action={<Button type="button" size="sm" variant="outline" loading={assist.isPending} onClick={() => assist.mutate()}><Wand2 /> Review my listing</Button>} /><CardBody className="space-y-4">
        {tips && (tips.length ? <Alert tone="amber" title="Suggestions (nothing changes until you edit)"><ul className="list-disc pl-5">{tips.map((x, i) => <li key={i}><b>{label(x.field)}:</b> {x.issue}. {x.suggestion}</li>)}</ul></Alert> : <Alert tone="green">No issues found.</Alert>)}
        <div className="grid gap-4 sm:grid-cols-2">
          {t("title", "Title", { required: true, minLength: 3 }, true)}
          {sel("opportunity_type", "Type", OPPORTUNITY_TYPES, false, true)}
          <Field label="Category" htmlFor="category_id"><Select id="category_id" value={String(v.category_id)} onChange={(e) => set("category_id", e.target.value)}><option value="">—</option>{cats.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></Field>
          {t("vacancies", "Vacancies", { type: "number", min: 1, step: 1 })}
        </div>
        <Field label="Short description" htmlFor="short_description" required hint="10–500 characters, shown on cards"><Input id="short_description" value={String(v.short_description)} onChange={(e) => set("short_description", e.target.value)} maxLength={500} /></Field>
        <Field label="Full description" htmlFor="description" required hint="At least 30 characters"><Textarea id="description" rows={6} value={String(v.description)} onChange={(e) => set("description", e.target.value)} /></Field>
        <Field label="Responsibilities" htmlFor="responsibilities" hint="One per line"><Textarea id="responsibilities" rows={4} value={String(v.responsibilities)} onChange={(e) => set("responsibilities", e.target.value)} /></Field>
        <Field label="Requirements / qualifications" htmlFor="requirements"><Textarea id="requirements" rows={4} value={String(v.requirements)} onChange={(e) => set("requirements", e.target.value)} /></Field>
      </CardBody></Card>

      <Card><CardHeader title="Skills" description="Required skills carry most of the match score. Mark a skill mandatory only if candidates without it cannot be considered."
        action={<Button type="button" size="sm" variant="outline" loading={ext.isPending} onClick={() => ext.mutate()} disabled={String(v.description).length < 10}><Sparkles /> Suggest from description</Button>} /><CardBody className="space-y-3">
        {extract && (
          <Alert tone="blue" title="Suggested from your text">
            <p className="text-xs">{extract.note}</p>
            <div className="mt-2 space-y-2">
              {!!extract.required_skills.length && <div className="flex flex-wrap items-center gap-1">Required: {extract.required_skills.map((s) => <Badge key={s.skill_id} tone="brand">{s.name}</Badge>)}<Button type="button" size="sm" variant="outline" onClick={() => addSuggested(extract.required_skills.map((s) => s.name), "required")}>Add as required</Button></div>}
              {!!extract.preferred_skills.length && <div className="flex flex-wrap items-center gap-1">Preferred: {extract.preferred_skills.map((s) => <Badge key={s.skill_id}>{s.name}</Badge>)}<Button type="button" size="sm" variant="outline" onClick={() => addSuggested(extract.preferred_skills.map((s) => s.name), "preferred")}>Add as preferred</Button></div>}
              {(extract.min_education || extract.experience_level) && <div className="flex flex-wrap items-center gap-2 text-xs">Detected: {extract.min_education && `education ${label(extract.min_education)}`} {extract.experience_level && `· experience ${label(extract.experience_level)}`}
                <Button type="button" size="sm" variant="outline" onClick={() => { if (extract.min_education) set("min_education", extract.min_education); if (extract.experience_level) set("experience_level", extract.experience_level); }}>Apply</Button></div>}
              {!extract.required_skills.length && !extract.preferred_skills.length && <p>No known skills found in the text.</p>}
            </div>
          </Alert>
        )}
        {skills.map((s, i) => (
          <div key={i} className="grid items-end gap-2 rounded-md border border-slate-200 p-3 sm:grid-cols-[1fr_130px_110px_150px_auto_auto]">
            <Field label="Skill"><SkillAutocomplete value={s.name} onChange={(x) => setSkills(skills.map((y, j) => (j === i ? { ...y, name: x } : y)))} /></Field>
            <Field label="Kind"><Select value={s.kind} onChange={(e) => setSkills(skills.map((y, j) => (j === i ? { ...y, kind: e.target.value as SkillRow["kind"], is_mandatory: e.target.value === "preferred" ? false : y.is_mandatory } : y)))}><option value="required">Required</option><option value="preferred">Preferred</option></Select></Field>
            <Field label="Importance"><Select value={s.importance} onChange={(e) => setSkills(skills.map((y, j) => (j === i ? { ...y, importance: Number(e.target.value) } : y)))}>{[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}</Select></Field>
            <Field label="Min. level"><Select value={s.min_proficiency} onChange={(e) => setSkills(skills.map((y, j) => (j === i ? { ...y, min_proficiency: e.target.value } : y)))}><option value="">Any</option>{PROFICIENCIES.map((p) => <option key={p} value={p}>{label(p)}</option>)}</Select></Field>
            <Checkbox className="pb-2" disabled={s.kind === "preferred"} checked={s.is_mandatory} onChange={(e) => setSkills(skills.map((y, j) => (j === i ? { ...y, is_mandatory: e.target.checked } : y)))} label="Mandatory" />
            <Button type="button" size="icon" variant="ghost" aria-label="Remove skill" onClick={() => setSkills(skills.filter((_, j) => j !== i))}><Trash2 /></Button>
          </div>
        ))}
        <Button type="button" variant="outline" size="sm" onClick={() => setSkills([...skills, { name: "", kind: "required", importance: 3, min_proficiency: "", is_mandatory: false }])}><Plus /> Add skill</Button>
      </CardBody></Card>

      <Card><CardHeader title="Eligibility" /><CardBody className="grid gap-4 sm:grid-cols-2">
        {sel("experience_level", "Experience level", EXPERIENCE_LEVELS)}
        {sel("min_education", "Minimum education", EDUCATION_LEVELS, true)}
        {sel("preferred_education", "Preferred education", EDUCATION_LEVELS, true)}
        {t("required_degree_field", "Required field of study")}
        {t("mandatory_certifications", "Mandatory certifications", { placeholder: "Comma separated" })}
        <Field label="Work authorization required for" htmlFor="work_authorization_country">
          <CountrySelect id="work_authorization_country" includeEmpty emptyLabel="Any country" value={String(v.work_authorization_country ?? "")} onChange={(e) => set("work_authorization_country", e.target.value)} />
        </Field>
        <Checkbox checked={!!v.education_mandatory} onChange={(e) => set("education_mandatory", e.target.checked)} label="Education requirement is mandatory" />
        <Checkbox checked={!!v.onsite_availability_required} onChange={(e) => set("onsite_availability_required", e.target.checked)} label="Candidates must be available on site" />
      </CardBody></Card>

      <Card><CardHeader title="Compensation, location and schedule" /><CardBody className="grid gap-4 sm:grid-cols-3">
        {sel("compensation", "Compensation", COMPENSATIONS)}
        {v.compensation !== "unpaid" && <>{t("compensation_min", "Minimum", { type: "number", min: 0, step: "any" })}{t("compensation_max", "Maximum", { type: "number", min: 0, step: "any" })}{t("currency", "Currency", { maxLength: 3 }, paid)}{sel("pay_frequency", "Pay frequency", PAY_FREQUENCIES, true)}</>}
        {sel("work_arrangement", "Work arrangement", WORK_ARRANGEMENTS)}
        {t("location", "Location label")}{t("city", "City")}
        <Field label="Country" htmlFor="country" required={needsLocation}>
          <CountrySelect id="country" includeEmpty={!needsLocation} value={String(v.country ?? "")} onChange={(e) => set("country", e.target.value)} />
        </Field>
        {t("duration", "Duration", { placeholder: "6 months" })}{t("duration_months", "Duration (months)", { type: "number", min: 0, step: 1 })}{t("working_hours", "Working hours")}
        {t("start_date", "Start date", { type: "date" })}{t("application_deadline", "Application deadline", { type: "datetime-local" })}
      </CardBody></Card>

      <Card><CardHeader title="Application" /><CardBody className="space-y-4">
        <Field label="Application instructions" htmlFor="application_instructions"><Textarea id="application_instructions" rows={3} value={String(v.application_instructions)} onChange={(e) => set("application_instructions", e.target.value)} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">{t("contact_person", "Contact person")}{t("contact_email", "Contact email (internal)", { type: "email" })}</div>
        <h3 className="text-sm font-semibold">Screening questions</h3>
        {questions.map((q, i) => (
          <div key={i} className="grid items-end gap-2 rounded-md border border-slate-200 p-3 sm:grid-cols-[1fr_160px_auto_auto]">
            <Field label="Question"><Input value={q.question} onChange={(e) => setQuestions(questions.map((y, j) => (j === i ? { ...y, question: e.target.value } : y)))} /></Field>
            <Field label="Answer type"><Select value={q.question_type} onChange={(e) => setQuestions(questions.map((y, j) => (j === i ? { ...y, question_type: e.target.value } : y)))}><option value="text">Short text</option><option value="textarea">Long text</option><option value="yes_no">Yes / no</option><option value="single_choice">Single choice</option></Select></Field>
            <Checkbox className="pb-2" checked={q.is_required} onChange={(e) => setQuestions(questions.map((y, j) => (j === i ? { ...y, is_required: e.target.checked } : y)))} label="Required" />
            <Button type="button" size="icon" variant="ghost" aria-label="Remove question" onClick={() => setQuestions(questions.filter((_, j) => j !== i))}><Trash2 /></Button>
            {q.question_type === "single_choice" && <Field label="Options (comma separated)" className="sm:col-span-4"><Input value={q.options} onChange={(e) => setQuestions(questions.map((y, j) => (j === i ? { ...y, options: e.target.value } : y)))} /></Field>}
          </div>
        ))}
        <Button type="button" variant="outline" size="sm" onClick={() => setQuestions([...questions, { question: "", question_type: "textarea", is_required: false, options: "" }])}><Plus /> Add question</Button>
      </CardBody></Card>
      <div className="flex justify-end gap-2"><Button type="submit" size="lg" loading={save.isPending}>{initial ? "Save changes" : "Save as draft"}</Button></div>
    </form>
  );
}
