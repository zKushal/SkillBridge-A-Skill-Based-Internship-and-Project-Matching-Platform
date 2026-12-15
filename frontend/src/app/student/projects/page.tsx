"use client";
import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api, type Paged } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/form";
import { EmptyState, ErrorState, PageHeader, Pagination, Spinner } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ProjectCard, ProjectForm, type Project } from "@/components/projects/project-components";

export default function StudentProjects() {
  const router = useRouter();
  const [open, setOpen] = React.useState(false);
  const [q, setQ] = React.useState("");
  const [page, setPage] = React.useState(1);
  const mine = useQuery({ queryKey: ["projects", "mine"], queryFn: () => api.get<Paged<Project>>("/project-opportunities", { mine: true, page_size: 50 }) });
  const browse = useQuery({ queryKey: ["projects", "browse", q, page], queryFn: () => api.get<Paged<Project>>("/project-opportunities", { q, page, page_size: 12 }) });
  return (
    <div>
      <PageHeader title="Projects" description="Collaborate with other students and organizations." actions={<Button onClick={() => setOpen(true)}>Create a project</Button>} />
      <Tabs defaultValue="mine">
        <TabsList><TabsTrigger value="mine">My projects</TabsTrigger><TabsTrigger value="browse">Browse open projects</TabsTrigger></TabsList>
        <TabsContent value="mine">
          {mine.isLoading ? <Spinner /> : mine.error ? <ErrorState error={mine.error} /> : mine.data?.items.length ?
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{mine.data.items.map((p) => <ProjectCard key={p.id} p={p} base="/student/projects" />)}</div>
            : <EmptyState title="You are not part of any project yet" description="Create one or request to join an open project." />}
        </TabsContent>
        <TabsContent value="browse">
          <Input className="mb-4 max-w-sm" placeholder="Search projects" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search projects" />
          {browse.isLoading ? <Spinner /> : browse.data?.items.length ? <>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">{browse.data.items.map((p) => <ProjectCard key={p.id} p={p} base="/student/projects" />)}</div>
            <Pagination page={page} pageSize={12} total={browse.data.total} onPage={setPage} /></> : <EmptyState title="No open projects" />}
        </TabsContent>
      </Tabs>
      <Dialog open={open} onOpenChange={setOpen} title="Create a project" wide>
        <ProjectForm onSaved={(p) => { setOpen(false); router.push(`/student/projects/${p.id}`); }} />
      </Dialog>
    </div>
  );
}
