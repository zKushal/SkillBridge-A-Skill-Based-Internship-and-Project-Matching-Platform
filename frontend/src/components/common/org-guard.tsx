"use client";
import Link from "next/link";
import { useOrg } from "@/lib/auth";
import { Alert, EmptyState } from "@/components/ui/misc";
import { Button } from "@/components/ui/button";

/** Renders children with the current organization id, or an explanation if there is none / it is not verified. */
export function WithOrg({ children, requireVerified }: { children: (orgId: string, role: string, verified: boolean) => React.ReactNode; requireVerified?: boolean }) {
  const { org } = useOrg();
  if (!org) return <EmptyState title="You are not a member of an organization" description="Register an organization or accept an invitation." />;
  const verified = org.verification_status === "verified";
  if (requireVerified && !verified) return (
    <Alert tone="amber" title="Your organization is not verified yet">
      This feature becomes available after an administrator verifies your organization.
      <div className="mt-2"><Button asChild size="sm" variant="outline"><Link href="/provider/verification">Go to verification</Link></Button></div>
    </Alert>
  );
  return <>{children(org.organization_id, org.role, verified)}</>;
}
