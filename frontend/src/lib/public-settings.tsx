"use client";
import { useQuery } from "@tanstack/react-query";
import { Megaphone } from "lucide-react";
import { api } from "@/lib/api";

export type PublicSettings = { app_name: string; maintenance_banner: string | null; support_email: string | null; llm_enabled: boolean };

export function usePublicSettings() {
  return useQuery({ queryKey: ["public-settings"], queryFn: () => api.get<PublicSettings>("/settings/public"), staleTime: 5 * 60_000 });
}

/** Site-wide notice set by administrators (Admin > Settings > Maintenance banner). */
export function MaintenanceBanner() {
  const { data } = usePublicSettings();
  if (!data?.maintenance_banner) return null;
  return (
    <div role="status" className="flex items-center justify-center gap-2 bg-amber-100 px-4 py-2 text-center text-sm text-amber-900">
      <Megaphone className="h-4 w-4 shrink-0" />{data.maintenance_banner}
    </div>
  );
}

export function SupportEmail() {
  const { data } = usePublicSettings();
  if (!data?.support_email) return null;
  return <a className="hover:text-slate-800" href={`mailto:${data.support_email}`}>Support: {data.support_email}</a>;
}
