"use client";
import { fmtDate, label } from "@/lib/utils";
import { Badge, Card, CardBody, CardHeader, KV } from "@/components/ui/misc";

export type CandidateProfile = {
  id: string; full_name: string; email: string | null; phone: string | null; headline: string | null; about: string | null; city: string | null; country: string | null;
  photo_url: string | null; github_url: string | null; linkedin_url: string | null; portfolio_url: string | null;
  skills: { name: string; proficiency: string; years: number | null }[];
  education: { institution: string; degree: string; major: string | null; start_year: number; end_year: number | null; is_current: boolean }[];
  experience: { organization: string; position: string; employment_type: string; start_date: string; end_date: string | null; is_current: boolean; description: string | null }[];
  projects: { title: string; description: string; technologies: string[]; github_url: string | null; live_url: string | null }[];
  certifications: { name: string; issuer: string | null; issue_date: string | null }[];
};

export function CandidateProfileView({ p }: { p: CandidateProfile }) {
  const link = (u: string | null, t: string) => (u ? <a className="text-brand-700 hover:underline" href={u} target="_blank" rel="noopener noreferrer nofollow">{t}</a> : null);
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex items-start gap-4">
          {p.photo_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={p.photo_url + "?thumb=true"} alt="" className="h-16 w-16 rounded-full object-cover" />) : <div className="flex h-16 w-16 items-center justify-center rounded-full bg-slate-100 text-xl font-bold text-slate-400">{p.full_name.slice(0, 1)}</div>}
          <div className="flex-1">
            <h2 className="text-lg font-semibold">{p.full_name}</h2>
            {p.headline && <p className="text-sm text-slate-600">{p.headline}</p>}
            <p className="text-xs text-slate-500">{[p.city, p.country].filter(Boolean).join(", ")}</p>
            <div className="mt-1 flex flex-wrap gap-3 text-sm">{link(p.github_url, "GitHub")}{link(p.linkedin_url, "LinkedIn")}{link(p.portfolio_url, "Portfolio")}</div>
          </div>
        </div>
        {p.about && <p className="prose-text mt-3">{p.about}</p>}
        <div className="mt-3"><KV items={[["Email", p.email ?? "Hidden by the candidate"], ["Phone", p.phone ?? "Hidden by the candidate"]]} /></div>
      </Card>
      <Card><CardHeader title="Skills" /><CardBody className="flex flex-wrap gap-1.5">{p.skills.map((s) => <Badge key={s.name} tone="brand">{s.name} · {label(s.proficiency)}{s.years ? ` · ${s.years}y` : ""}</Badge>)}</CardBody></Card>
      {!!p.education.length && <Card><CardHeader title="Education" /><CardBody><ul className="space-y-1 text-sm">{p.education.map((e, i) => <li key={i}><b>{e.degree}</b>, {e.institution}{e.major ? ` (${e.major})` : ""} · {e.start_year}–{e.is_current ? "present" : e.end_year ?? ""}</li>)}</ul></CardBody></Card>}
      {!!p.experience.length && <Card><CardHeader title="Experience" /><CardBody><ul className="space-y-2 text-sm">{p.experience.map((e, i) => <li key={i}><b>{e.position}</b> at {e.organization} · {label(e.employment_type)} · {fmtDate(e.start_date)} – {e.is_current ? "present" : fmtDate(e.end_date)}{e.description && <p className="text-slate-600">{e.description}</p>}</li>)}</ul></CardBody></Card>}
      {!!p.projects.length && <Card><CardHeader title="Projects" /><CardBody><ul className="space-y-2 text-sm">{p.projects.map((x, i) => <li key={i}><b>{x.title}</b> {x.technologies.length ? `· ${x.technologies.join(", ")}` : ""}<p className="text-slate-600">{x.description}</p><div className="flex gap-3">{link(x.github_url, "Code")}{link(x.live_url, "Live")}</div></li>)}</ul></CardBody></Card>}
      {!!p.certifications.length && <Card><CardHeader title="Certifications" /><CardBody><ul className="text-sm">{p.certifications.map((c, i) => <li key={i}>{c.name}{c.issuer ? ` · ${c.issuer}` : ""}{c.issue_date ? ` · ${fmtDate(c.issue_date)}` : ""}</li>)}</ul></CardBody></Card>}
    </div>
  );
}
