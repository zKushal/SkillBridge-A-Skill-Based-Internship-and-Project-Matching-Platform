"use client";
import * as React from "react";
import Link from "next/link";
import { use } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, CalendarClock, MapPin, Paperclip, Wallet } from "lucide-react";
import { toast } from "sonner";
import { api, errorMessage } from "@/lib/api";
import { useMe } from "@/lib/auth";
import type { Opportunity, OpportunityFull } from "@/lib/types";
import { fmtDate, label, money } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert, Badge, Card, CardBody, CardHeader, ErrorState, KV, ScoreBadge, Spinner, StatusBadge } from "@/components/ui/misc";
import { OpportunityCard, OrgLogo, SaveButton } from "@/components/opportunity/opportunity-card";
import { ReportButton } from "@/components/common/report-button";

export default function OpportunityPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: me } = useMe();
  const q = useQuery({ queryKey: ["opportunity", id], queryFn: () => api.get<OpportunityFull>(`/opportunities/${id}`) });
  const similar = useQuery({ queryKey: ["similar", id], queryFn: () => api.get<Opportunity[]>(`/opportunities/${id}/similar`), enabled: !!q.data });
  const [applyOpen, setApplyOpen] = React.useState(false);
  if (q.isLoading) return <Spinner />;
  if (q.error) return <div className="mx-auto max-w-3xl p-8"><ErrorState error={q.error} /></div>;
  const o = q.data!;
  const isStudent = !!me?.roles.includes("student");
  const pay = o.compensation === "paid" ? money(o.compensation_min, o.compensation_max, o.currency, o.pay_frequency) : label(o.compensation);
  const required = o.skills.filter((s) => s.kind === "required");
  const preferred = o.skills.filter((s) => s.kind === "preferred");

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      {o.preview && <Alert tone="amber" className="mb-4" title="Preview">This listing is not public (status: {label(o.status)}).</Alert>}
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="space-y-6">
          <Card className="p-6">
            <div className="flex items-start gap-4">
              <OrgLogo url={o.organization.logo_url} name={o.organization.name} size={56} />
              <div className="flex-1">
                <h1 className="text-2xl font-bold">{o.title}</h1>
                <Link href={`/organizations/${o.organization.slug}`} className="mt-1 flex items-center gap-1 text-slate-600 hover:text-brand-700">
                  {o.organization.name}{o.organization.is_verified && <BadgeCheck className="h-4 w-4 text-brand-600" aria-label="Verified" />}
                </Link>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Badge tone="brand">{label(o.opportunity_type)}</Badge><Badge>{label(o.work_arrangement)}</Badge>
                  {o.category && <Badge>{o.category.name}</Badge>}<StatusBadge status={o.status} />
                </div>
              </div>
              <SaveButton id={o.id} saved={o.saved} />
            </div>
            <div className="mt-5 grid gap-3 text-sm text-slate-600 sm:grid-cols-3">
              <span className="flex items-center gap-2"><MapPin className="h-4 w-4" />{o.location || label(o.work_arrangement)}</span>
              <span className="flex items-center gap-2"><Wallet className="h-4 w-4" />{pay || "—"}</span>
              <span className="flex items-center gap-2"><CalendarClock className="h-4 w-4" />{o.application_deadline ? `Apply by ${fmtDate(o.application_deadline, true)}` : "No deadline"}</span>
            </div>
          </Card>
          <Card>
            <CardHeader title="About this opportunity" />
            <CardBody className="space-y-5">
              <p className="prose-text">{o.description}</p>
              {o.responsibilities && <div><h3 className="mb-1 font-semibold">Responsibilities</h3><p className="prose-text">{o.responsibilities}</p></div>}
              {o.requirements && <div><h3 className="mb-1 font-semibold">Requirements</h3><p className="prose-text">{o.requirements}</p></div>}
              <KV items={[
                ["Experience level", label(o.experience_level)], ["Minimum education", label(o.min_education)],
                ["Preferred education", label(o.preferred_education)], ["Degree field", o.required_degree_field],
                ["Duration", o.duration], ["Working hours", o.working_hours], ["Start date", o.start_date ? fmtDate(o.start_date) : null],
                ["Vacancies", o.vacancies], ["Mandatory certifications", o.mandatory_certifications?.join(", ")],
                ["Work authorization", o.work_authorization_country], ["On-site availability", o.onsite_availability_required ? "Required" : null],
                ["Contact person", o.contact_person],
              ]} />
              {o.application_instructions && <Alert tone="blue" title="How to apply">{o.application_instructions}</Alert>}
              {!!o.attachments?.length && (
                <div><h3 className="mb-2 font-semibold">Attachments</h3>
                  <ul className="space-y-1 text-sm">{o.attachments.map((a) => <li key={a.id}><a className="inline-flex items-center gap-1 text-brand-700 hover:underline" href={a.url} target="_blank" rel="noreferrer"><Paperclip className="h-4 w-4" />{a.title || a.file_name}</a></li>)}</ul>
                </div>
              )}
              {!!o.image_urls?.length && <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">{o.image_urls.map((u) => (
                // eslint-disable-next-line @next/next/no-img-element
                <img key={u} src={u} alt="" className="h-32 w-full rounded-md object-cover" />))}</div>}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Skills" description="* marks a mandatory skill" />
            <CardBody className="space-y-4">
              <div><h3 className="mb-2 text-sm font-semibold">Required</h3><SkillTable skills={required} /></div>
              {!!preferred.length && <div><h3 className="mb-2 text-sm font-semibold">Preferred</h3><SkillTable skills={preferred} /></div>}
            </CardBody>
          </Card>
        </div>
        <div className="space-y-4">
          <Card className="p-5">
            {o.match && (
              <div className="mb-4">
                <p className="text-sm text-slate-500">Your compatibility</p>
                <ScoreBadge score={o.match.score} eligible={o.match.is_eligible} className="mt-1" />
                <Link href={`/student/recommendations/${o.id}`} className="mt-2 block text-sm text-brand-700 hover:underline">See full explanation</Link>
              </div>
            )}
            {o.my_application ? (
              <div className="space-y-2 text-sm">
                <p>You applied on {fmtDate(o.my_application.submitted_at)}.</p>
                <StatusBadge status={o.my_application.status} />
                <Button asChild variant="outline" className="w-full"><Link href={`/student/applications/${o.my_application.id}`}>View application</Link></Button>
              </div>
            ) : null}
            {(!o.my_application || ["withdrawn", "rejected", "archived"].includes(o.my_application.status)) && (
              isStudent ? (
                o.accepting_applications ? <Button className="mt-2 w-full" size="lg" onClick={() => setApplyOpen(true)}>Apply now</Button>
                  : <Alert tone="amber">{o.apply_blocked_reason || "Not accepting applications"}</Alert>
              ) : !me ? (
                <Button asChild className="w-full" size="lg"><Link href={`/login?next=/opportunities/${o.id}`}>Log in to apply</Link></Button>
              ) : <p className="text-sm text-slate-500">Only student accounts can apply.</p>
            )}
            {me && <div className="mt-3 border-t pt-3"><ReportButton targetType="opportunity" targetId={o.id} /></div>}
          </Card>
          {!!similar.data?.length && (
            <div><h3 className="mb-2 font-semibold">Similar opportunities</h3><div className="space-y-3">{similar.data.slice(0, 4).map((s) => <OpportunityCard key={s.id} o={s} />)}</div></div>
          )}
        </div>
      </div>
      {isStudent && <ApplyDialog open={applyOpen} onOpenChange={setApplyOpen} o={o} />}
    </div>
  );
}

function SkillTable({ skills }: { skills: OpportunityFull["skills"] }) {
  return (
    <ul className="divide-y divide-slate-100 rounded-md border border-slate-200 text-sm">
      {skills.map((s) => (
        <li key={s.skill_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
          <span className="font-medium">{s.name}{s.is_mandatory && <span className="text-red-600"> *</span>}</span>
          <span className="text-xs text-slate-500">{s.min_proficiency ? `${label(s.min_proficiency)} level · ` : ""}importance {s.importance}/5</span>
        </li>
      ))}
    </ul>
  );
}

type Resume = { id: string; title: string; is_default: boolean; file_name: string | null };

function ApplyDialog({ open, onOpenChange, o }: { open: boolean; onOpenChange: (v: boolean) => void; o: OpportunityFull }) {
  const qc = useQueryClient();
  const router = useRouter();
  const resumes = useQuery({ queryKey: ["resumes"], queryFn: () => api.get<Resume[]>("/resumes"), enabled: open });
  const [resumeId, setResumeId] = React.useState("");
  const [cover, setCover] = React.useState("");
  const [portfolio, setPortfolio] = React.useState("");
  const [share, setShare] = React.useState(true);
  const [confirm, setConfirm] = React.useState(false);
  const [answers, setAnswers] = React.useState<Record<string, string>>({});
  const [error, setError] = React.useState<string | null>(null);
  React.useEffect(() => { const d = resumes.data?.find((r) => r.is_default); if (d && !resumeId) setResumeId(d.id); }, [resumes.data, resumeId]);
  const m = useMutation({
    mutationFn: () => api.post<{ id: string }>(`/applications/opportunities/${o.id}`, {
      resume_id: resumeId || null, cover_letter: cover || null, portfolio_url: portfolio || null, share_resume: share, confirm,
      answers: Object.entries(answers).filter(([, v]) => v.trim()).map(([question_id, answer]) => ({ question_id, answer })),
    }),
    onSuccess: (a) => {
      toast.success("Application submitted");
      qc.invalidateQueries({ queryKey: ["opportunity", o.id] });
      qc.invalidateQueries({ queryKey: ["applications"] });
      onOpenChange(false);
      router.push(`/student/applications/${a.id}`);
    },
    onError: (e) => setError(errorMessage(e)),
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={`Apply: ${o.title}`} description={o.organization.name} wide
      footer={<><Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button><Button disabled={!confirm} loading={m.isPending} onClick={() => { setError(null); m.mutate(); }}>Submit application</Button></>}>
      <div className="space-y-4">
        {error && <Alert tone="red">{error}</Alert>}
        <Field label="Resume" hint={<>Manage resumes in <Link className="text-brand-700 underline" href="/student/resumes">your profile</Link>.</>}>
          <Select value={resumeId} onChange={(e) => setResumeId(e.target.value)}>
            <option value="">No resume</option>
            {resumes.data?.map((r) => <option key={r.id} value={r.id}>{r.title}{r.is_default ? " (default)" : ""}</option>)}
          </Select>
        </Field>
        {resumeId && <Checkbox checked={share} onChange={(e) => setShare(e.target.checked)} label={`Share this resume with ${o.organization.name}`} />}
        <Field label="Cover letter (optional)"><Textarea rows={5} value={cover} onChange={(e) => setCover(e.target.value)} maxLength={8000} /></Field>
        <Field label="Portfolio URL (optional)"><Input type="url" value={portfolio} onChange={(e) => setPortfolio(e.target.value)} placeholder="https://" /></Field>
        {o.questions.map((q) => (
          <Field key={q.id} label={q.question} required={q.is_required}>
            {q.question_type === "single_choice" ? (
              <Select value={answers[q.id] || ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}>
                <option value="">Choose…</option>{q.options.map((op) => <option key={op}>{op}</option>)}
              </Select>
            ) : q.question_type === "yes_no" ? (
              <Select value={answers[q.id] || ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}>
                <option value="">Choose…</option><option value="yes">Yes</option><option value="no">No</option>
              </Select>
            ) : q.question_type === "text" ? (
              <Input value={answers[q.id] || ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
            ) : (
              <Textarea value={answers[q.id] || ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
            )}
          </Field>
        ))}
        <Checkbox checked={confirm} onChange={(e) => setConfirm(e.target.checked)} label="I confirm that the information in my profile and application is accurate." />
      </div>
    </Dialog>
  );
}
