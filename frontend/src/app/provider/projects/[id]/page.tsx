"use client";
import { use } from "react";
import { ProjectDetail } from "@/components/projects/project-components";

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return <ProjectDetail id={id} />;
}
