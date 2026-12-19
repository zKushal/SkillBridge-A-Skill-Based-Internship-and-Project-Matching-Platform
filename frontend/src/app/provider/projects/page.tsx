"use client";
import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Badge, EmptyState, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { WithOrg } from "@/components/common/org-guard";
import { ProjectCard, ProjectForm, type Project } from "@/components/projects/project-components";

export default function Page() { return <WithOrg requireVerified>{(orgId, _role, verified) => <Inner orgId={orgId} verified={verified} />}</WithOrg>; }

function Inner({ orgId, verified }: { orgId: string; verified: boolean }) {
  const router = useRouter();
  const [open, setOpen] = React.useState(false);
  const r = useQuery({ queryKey: ["org-projects", orgId], queryFn: () => api.get<(Project & { pending_applications: number })[]>(`/project-opportunities/organization/${orgId}`) });
  return (
    <div>
      <PageHeader title="Projects" description={verified ? "Research, open-source and collaborative projects your organization runs." : "Unverified organizations can prepare drafts; publishing opens after verification."} actions={<Button onClick={() => setOpen(true)}>New project</Button>} />
      {r.isLoading ? <Spinner /> : r.error ? <ErrorState error={r.error} /> : r.data?.length ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{r.data.map((p) => (
          <div key={p.id} className="relative">
            {p.pending_applications > 0 && <Badge tone="amber" className="absolute right-3 top-3 z-10">{p.pending_applications} pending</Badge>}
            <ProjectCard p={p} base="/provider/projects" />
          </div>))}
        </div>
      ) : <EmptyState title="No projects yet" />}
      <Dialog open={open} onOpenChange={setOpen} title="New project" wide>
        <ProjectForm organizationId={orgId} onSaved={(p) => { setOpen(false); router.push(`/provider/projects/${p.id}`); }} />
      </Dialog>
    </div>
  );
}
