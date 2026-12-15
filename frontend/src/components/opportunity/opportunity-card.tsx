"use client";
import Link from "next/link";
import { BadgeCheck, Bookmark, BookmarkCheck, Briefcase, CalendarClock, MapPin, Wallet } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import type { Opportunity } from "@/lib/types";
import { api } from "@/lib/api";
import { fmtDate, label, money } from "@/lib/utils";
import { Badge, Card, ScoreBadge } from "@/components/ui/misc";
import { Button } from "@/components/ui/button";

export function OrgLogo({ url, name, size = 40 }: { url?: string | null; name: string; size?: number }) {
  return url ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={url + "?thumb=true"} alt={`${name} logo`} width={size} height={size} className="rounded-md border border-slate-200 object-cover" style={{ width: size, height: size }} />
  ) : (
    <div className="flex items-center justify-center rounded-md bg-brand-100 font-semibold text-brand-700" style={{ width: size, height: size }}>{name.slice(0, 1).toUpperCase()}</div>
  );
}

export function SkillChips({ skills, max = 8 }: { skills: { name: string; kind?: string; is_mandatory?: boolean }[]; max?: number }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {skills.slice(0, max).map((s) => (
        <Badge key={s.name} tone={s.kind === "preferred" ? "gray" : "brand"} title={s.kind === "preferred" ? "Preferred" : "Required"}>
          {s.name}{s.is_mandatory ? " *" : ""}
        </Badge>
      ))}
      {skills.length > max && <Badge>+{skills.length - max}</Badge>}
    </div>
  );
}

export function SaveButton({ id, saved }: { id: string; saved?: boolean }) {
  const qc = useQueryClient();
  const m = useMutation({
    mutationFn: () => (saved ? api.del(`/opportunities/${id}/save`) : api.post(`/opportunities/${id}/save`)),
    onSuccess: () => {
      toast.success(saved ? "Removed from saved" : "Saved");
      qc.invalidateQueries({ queryKey: ["opportunity"] });
      qc.invalidateQueries({ queryKey: ["search"] });
      qc.invalidateQueries({ queryKey: ["saved"] });
      qc.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });
  if (saved === undefined) return null;
  return (
    <Button variant="ghost" size="icon" onClick={(e) => { e.preventDefault(); m.mutate(); }} loading={m.isPending} aria-label={saved ? "Unsave" : "Save"} title={saved ? "Unsave" : "Save"}>
      {!m.isPending && (saved ? <BookmarkCheck className="text-brand-600" /> : <Bookmark />)}
    </Button>
  );
}

export function OpportunityCard({ o, href }: { o: Opportunity; href?: string }) {
  const pay = o.compensation === "paid" ? money(o.compensation_min, o.compensation_max, o.currency, o.pay_frequency) : label(o.compensation);
  return (
    <Card className="flex flex-col p-4 transition hover:border-brand-300 hover:shadow">
      <div className="flex items-start gap-3">
        <OrgLogo url={o.organization.logo_url} name={o.organization.name} />
        <div className="min-w-0 flex-1">
          <Link href={href || `/opportunities/${o.id}`} className="line-clamp-2 font-semibold text-slate-900 hover:text-brand-700">{o.title}</Link>
          <div className="mt-0.5 flex items-center gap-1 text-sm text-slate-600">
            {o.organization.name}
            {o.organization.is_verified && <BadgeCheck className="h-4 w-4 text-brand-600" aria-label="Verified organization" />}
          </div>
        </div>
        {o.match && <ScoreBadge score={o.match.score} />}
        <SaveButton id={o.id} saved={o.saved} />
      </div>
      {o.short_description && <p className="mt-3 line-clamp-2 text-sm text-slate-600">{o.short_description}</p>}
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
        <span className="flex items-center gap-1"><Briefcase className="h-3.5 w-3.5" />{label(o.opportunity_type)}</span>
        <span className="flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{label(o.work_arrangement)}{o.location ? ` · ${o.location}` : ""}</span>
        {pay && <span className="flex items-center gap-1"><Wallet className="h-3.5 w-3.5" />{pay}</span>}
        {o.application_deadline && <span className="flex items-center gap-1"><CalendarClock className="h-3.5 w-3.5" />Apply by {fmtDate(o.application_deadline)}</span>}
      </div>
      <div className="mt-3"><SkillChips skills={o.skills} max={6} /></div>
      {o.match && o.match.missing.length > 0 && (
        <p className="mt-2 text-xs text-slate-500">Missing: {o.match.missing.slice(0, 4).join(", ")}{o.match.missing.length > 4 ? "…" : ""}</p>
      )}
    </Card>
  );
}
