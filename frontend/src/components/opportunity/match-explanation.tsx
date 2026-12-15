"use client";
import type { MatchExplanation } from "@/lib/types";
import { label } from "@/lib/utils";
import { Alert, Badge, Card, CardBody, CardHeader, Progress, ScoreBadge } from "@/components/ui/misc";

const COMP: [keyof MatchExplanation, string, string][] = [
  ["required_score", "required_skills", "Required skills"], ["preferred_score", "preferred_skills", "Preferred skills"],
  ["proficiency_score", "proficiency", "Proficiency"], ["education_score", "education_experience", "Education & experience"],
  ["preference_score", "location_preferences", "Location & preferences"],
];
const TYPE_TONE: Record<string, "green" | "blue" | "amber" | "purple" | "red"> = { exact: "green", alias: "blue", related: "amber", semantic: "purple", missing: "red" };

export function MatchBreakdown({ m, audience = "student" }: { m: MatchExplanation; audience?: "student" | "provider" }) {
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader title="Compatibility score" description={m.notice || "Advisory only. It compares a profile with the listed requirements and is not a hiring decision."}
          action={<ScoreBadge score={m.total_score} eligible={m.is_eligible} />} />
        <CardBody className="space-y-3">
          {COMP.map(([k, w, l]) => {
            const v = m[k] as number | null;
            const weight = m.applied_weights?.[w] ?? 0;
            return (
              <div key={k} className="grid grid-cols-[180px_1fr_110px] items-center gap-3 text-sm">
                <span>{l}</span>
                {v == null ? <span className="text-xs text-slate-400">not applicable (weight redistributed)</span> : <Progress value={v} />}
                <span className="text-right text-xs text-slate-500">{v == null ? "—" : `${v}%`} · weight {weight}%</span>
              </div>
            );
          })}
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">{m.explanation.map((e) => <li key={e}>{e}</li>)}</ul>
          <p className="text-xs text-slate-400">Algorithm {m.algorithm_version}{m.semantic_used ? " · semantic similarity used" : " · exact, alias and related-skill matching"}{m.reproducible !== undefined ? ` · reproducible: ${m.reproducible ? "yes" : "no"}` : ""}</p>
        </CardBody>
      </Card>
      {!m.is_eligible || m.eligibility_issues.length ? (
        <Alert tone={m.is_eligible ? "amber" : "red"} title={m.is_eligible ? "Eligibility notes" : "Mandatory requirements not met"}>
          <ul className="list-disc pl-5">{m.eligibility_issues.map((i) => <li key={i.requirement}>{i.message} <span className="text-xs">({i.status})</span></li>)}</ul>
        </Alert>
      ) : null}
      {m.details && (
        <Card>
          <CardHeader title="Skill by skill" />
          <CardBody>
            <ul className="divide-y divide-slate-100">{m.details.map((d) => (
              <li key={d.skill} className="flex flex-wrap items-start justify-between gap-2 py-2.5 text-sm">
                <div><span className="font-medium">{d.skill}</span> <span className="text-xs text-slate-400">({d.kind})</span><p className="text-xs text-slate-500">{d.note}</p></div>
                <div className="flex items-center gap-2">
                  {d.evidence === "self_reported" && <Badge>self-reported</Badge>}{d.evidence === "evidenced" && <Badge tone="green">evidenced</Badge>}
                  {d.proficiency_met === false && <Badge tone="amber">below level</Badge>}
                  <Badge tone={TYPE_TONE[d.match_type]}>{label(d.match_type)}{d.match_type !== "missing" && d.match_type !== "exact" && d.match_type !== "alias" ? ` · ${Math.round(d.credit * 100)}%` : ""}</Badge>
                </div>
              </li>))}</ul>
          </CardBody>
        </Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card><CardHeader title="Matched" /><CardBody className="flex flex-wrap gap-1">{m.matched_skills.length ? m.matched_skills.map((s) => <Badge key={s.skill} tone="green">{s.skill}</Badge>) : <span className="text-sm text-slate-500">None</span>}</CardBody></Card>
        <Card><CardHeader title="Partial credit" description="Related or similar skills, never counted as exact" /><CardBody className="flex flex-wrap gap-1">{m.partial_matches.length ? m.partial_matches.map((s) => <Badge key={s.skill} tone={TYPE_TONE[s.type] || "amber"} title={s.note}>{s.skill} ← {s.student_skill} · {Math.round(s.credit * 100)}%</Badge>) : <span className="text-sm text-slate-500">None</span>}</CardBody></Card>
        <Card><CardHeader title="Missing" /><CardBody className="flex flex-wrap gap-1">{m.missing_skills.length ? m.missing_skills.map((s) => <Badge key={s.skill} tone="red">{s.skill}{s.mandatory ? " *" : ""}</Badge>) : <span className="text-sm text-slate-500">None</span>}</CardBody></Card>
        <Card><CardHeader title={audience === "student" ? "Your other skills" : "Additional skills"} /><CardBody className="flex flex-wrap gap-1">{m.additional_skills.length ? m.additional_skills.map((s) => <Badge key={s}>{s}</Badge>) : <span className="text-sm text-slate-500">None</span>}</CardBody></Card>
      </div>
    </div>
  );
}
