"use client";
import { use } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";
import { CandidateProfileView, type CandidateProfile } from "@/components/provider/candidate-profile";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <WithOrg requireVerified>{(orgId) => <Inner orgId={orgId} id={id} />}</WithOrg>;
}

function Inner({ orgId, id }: { orgId: string; id: string }) {
  const r = useQuery({ queryKey: ["candidate", orgId, id], queryFn: () => api.get<CandidateProfile>(`/organizations/${orgId}/candidates/${id}`) });
  if (r.isLoading) return <Spinner />;
  if (r.error) return <ErrorState error={r.error} />;
  return (
    <div>
      <PageHeader title="Candidate profile" actions={<><Button variant="outline" asChild><Link href="/provider/candidates">Back</Link></Button><Button asChild><Link href={`/provider/messages?student=${id}`}>Message</Link></Button></>} />
      <CandidateProfileView p={r.data!} />
    </div>
  );
}
