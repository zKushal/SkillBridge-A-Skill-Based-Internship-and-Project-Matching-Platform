"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader, Spinner } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";
import { MessagesView } from "@/components/common/messages-view";

export default function Page() { return <Suspense fallback={<Spinner />}><Inner /></Suspense>; }
function Inner() {
  const student = useSearchParams().get("student") || undefined;
  return <div><PageHeader title="Messages" /><WithOrg requireVerified>{(orgId) => <MessagesView orgId={orgId} startWith={student ? { studentId: student } : undefined} />}</WithOrg></div>;
}
