"use client";
import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { api, ApiError } from "./api";

export type Membership = { organization_id: string; organization_name: string; role: string; verification_status: string };
export type Me = {
  id: string; email: string; full_name: string; phone: string | null; country: string | null; location: string | null;
  status: string; roles: string[]; email_verified: boolean; must_change_password: boolean; memberships: Membership[];
  created_at: string;
};

export function useMe() {
  return useQuery<Me | null>({
    queryKey: ["me"],
    queryFn: async () => {
      try {
        return await api.get<Me>("/auth/me");
      } catch (e) {
        if (e instanceof ApiError && (e.status === 401 || e.status === 403)) return null;
        throw e;
      }
    },
    staleTime: 60_000,
    retry: false,
  });
}

export function homeFor(me: Me): string {
  if (me.must_change_password) return "/change-password";
  if (me.roles.includes("admin")) return "/admin";
  if (me.roles.includes("provider")) return "/provider";
  return "/student";
}

export function useLogout() {
  const qc = useQueryClient();
  const router = useRouter();
  return async () => {
    try { await api.post("/auth/logout"); } catch { /* session may already be gone */ }
    qc.clear();
    router.push("/login");
  };
}

/** Current organization for provider pages: first active membership (selection stored locally). */
export function useOrg() {
  const { data: me } = useMe();
  const [selected, setSelected] = React.useState<string | null>(null);
  React.useEffect(() => { setSelected(localStorage.getItem("sb_org")); }, []);
  const m = me?.memberships || [];
  const current = m.find((x) => x.organization_id === selected) || m[0] || null;
  const choose = (id: string) => { localStorage.setItem("sb_org", id); setSelected(id); };
  return { org: current, orgId: current?.organization_id || "", memberships: m, choose, role: current?.role };
}
