"use client";
import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { BadgeCheck } from "lucide-react";
import { api, fileUrl } from "@/lib/api";
import { label } from "@/lib/utils";
import { Input } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, Spinner } from "@/components/ui/misc";
import { OrgLogo } from "@/components/opportunity/opportunity-card";

type Org = { id: string; name: string; slug: string; org_type: string; industry: string | null; description: string | null; city: string | null; country: string | null; logo_file_id: string | null };

export default function Orgs() {
  const [q, setQ] = React.useState("");
  const [term, setTerm] = React.useState("");
  React.useEffect(() => { const t = setTimeout(() => setTerm(q), 300); return () => clearTimeout(t); }, [q]);
  const r = useQuery({ queryKey: ["orgs-public", term], queryFn: () => api.get<Org[]>("/organizations/public", { q: term, limit: 50 }) });
  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <h1 className="text-2xl font-bold">Verified organizations</h1>
      <p className="mt-1 text-sm text-slate-500">“Verified” means an administrator reviewed the organization’s submitted documents. It is not a legal certification.</p>
      <Input className="mt-4 max-w-md" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search organizations" aria-label="Search organizations" />
      <div className="mt-6">
        {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {r.data.map((o) => (
              <Link key={o.id} href={`/organizations/${o.slug}`}>
                <Card className="h-full p-4 transition hover:border-brand-300">
                  <div className="flex items-center gap-3">
                    <OrgLogo url={fileUrl(o.logo_file_id)} name={o.name} />
                    <div><div className="flex items-center gap-1 font-semibold">{o.name}<BadgeCheck className="h-4 w-4 text-brand-600" /></div>
                      <div className="text-xs text-slate-500">{label(o.org_type)}{o.industry ? ` · ${o.industry}` : ""}{o.city ? ` · ${o.city}` : ""}</div></div>
                  </div>
                  {o.description && <p className="mt-3 line-clamp-3 text-sm text-slate-600">{o.description}</p>}
                </Card>
              </Link>
            ))}
          </div>
        ) : <EmptyState title="No verified organizations found" />}
      </div>
    </div>
  );
}
