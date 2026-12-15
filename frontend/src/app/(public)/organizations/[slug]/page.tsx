"use client";
import Link from "next/link";
import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, Globe } from "lucide-react";
import { api, fileUrl } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { fmtDate, label } from "@/lib/utils";
import { Card, CardBody, CardHeader, EmptyState, ErrorState, KV, Spinner } from "@/components/ui/misc";
import { OrgLogo } from "@/components/opportunity/opportunity-card";
import { ReportButton } from "@/components/common/report-button";

type Resp = {
  organization: { id: string; name: string; org_type: string; industry: string | null; description: string | null; website: string | null; established_date: string | null; city: string | null; country: string | null; company_size: string | null; logo_file_id: string | null; cover_file_id: string | null; verified_at: string | null };
  opportunities: { id: string; title: string; opportunity_type: string; work_arrangement: string; location: string | null; application_deadline: string | null }[];
};

export default function OrgPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const { data: me } = useMe();
  const r = useQuery({ queryKey: ["org-public", slug], queryFn: () => api.get<Resp>(`/organizations/public/${slug}`) });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <div className="mx-auto max-w-3xl p-8"><ErrorState error={r.error} /></div>;
  const { organization: o, opportunities } = r.data!;
  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      {o.cover_file_id && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={fileUrl(o.cover_file_id)} alt="" className="mb-4 h-48 w-full rounded-lg object-cover" />
      )}
      <Card className="p-6">
        <div className="flex items-start gap-4">
          <OrgLogo url={fileUrl(o.logo_file_id)} name={o.name} size={64} />
          <div className="flex-1">
            <h1 className="flex items-center gap-2 text-2xl font-bold">{o.name}<BadgeCheck className="h-5 w-5 text-brand-600" aria-label="Verified" /></h1>
            <p className="text-sm text-slate-500">{label(o.org_type)}{o.industry ? ` · ${o.industry}` : ""}</p>
            {o.website && <a href={o.website} target="_blank" rel="noopener noreferrer nofollow" className="mt-1 inline-flex items-center gap-1 text-sm text-brand-700 hover:underline"><Globe className="h-4 w-4" />{o.website}</a>}
          </div>
          {me && <ReportButton targetType="organization" targetId={o.id} />}
        </div>
        {o.description && <p className="prose-text mt-4">{o.description}</p>}
        <div className="mt-4"><KV items={[["Location", [o.city, o.country].filter(Boolean).join(", ")], ["Established", o.established_date ? fmtDate(o.established_date) : null], ["Size", o.company_size], ["Verified since", o.verified_at ? fmtDate(o.verified_at) : null]]} /></div>
      </Card>
      <Card className="mt-6">
        <CardHeader title="Open opportunities" />
        <CardBody>
          {opportunities.length ? (
            <ul className="divide-y divide-slate-100">{opportunities.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <Link href={`/opportunities/${x.id}`} className="font-medium text-brand-700 hover:underline">{x.title}</Link>
                <span className="text-xs text-slate-500">{label(x.opportunity_type)} · {label(x.work_arrangement)}{x.application_deadline ? ` · apply by ${fmtDate(x.application_deadline)}` : ""}</span>
              </li>))}</ul>
          ) : <EmptyState title="No open opportunities right now" />}
        </CardBody>
      </Card>
    </div>
  );
}
