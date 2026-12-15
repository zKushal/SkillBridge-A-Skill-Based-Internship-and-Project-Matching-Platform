"use client";
import { use } from "react";
import { ProjectDetail } from "@/components/projects/project-components";

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <div className="mx-auto max-w-5xl px-4 py-8"><ProjectDetail id={id} /></div>;
}
