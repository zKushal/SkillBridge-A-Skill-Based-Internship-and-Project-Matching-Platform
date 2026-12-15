"use client";
import { PageHeader } from "@/components/ui/misc";
import { ChangePasswordCard, DeactivateCard, NotificationPrefsCard, SessionsCard } from "@/components/common/account-settings";

export default function Page() {
  return (
    <div className="space-y-6">
      <PageHeader title="Account settings" description="These settings apply to your personal account. Organization details are under Organization profile." />
      <NotificationPrefsCard />
      <ChangePasswordCard />
      <SessionsCard />
      <DeactivateCard />
    </div>
  );
}
