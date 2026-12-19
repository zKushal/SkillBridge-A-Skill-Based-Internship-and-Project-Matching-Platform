"use client";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { PageHeader } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";
import { OpportunityForm } from "@/components/provider/opportunity-form";

export default function NewOpp() {
  const router = useRouter();
  const qc = useQueryClient();
  return (
    <div>
      <PageHeader title="New opportunity" description="Saved as a draft. Publish it from the opportunity page once your organization is verified." />
      <WithOrg requireVerified>{(orgId) => <OpportunityForm orgId={orgId} onSaved={(o) => { qc.invalidateQueries({ queryKey: ["org-opps"] }); router.push(`/provider/opportunities/${o.id}`); }} />}</WithOrg>
    </div>
  );
}
