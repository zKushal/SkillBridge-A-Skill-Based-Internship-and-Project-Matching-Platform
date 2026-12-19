"use client";
import * as React from "react";
import { useMutation } from "@tanstack/react-query";
import { Flag } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Select, Textarea } from "@/components/ui/form";

export function ReportButton({ targetType, targetId }: { targetType: "opportunity" | "organization" | "user" | "project" | "message"; targetId: string }) {
  const [open, setOpen] = React.useState(false);
  const [reason, setReason] = React.useState("misleading");
  const [details, setDetails] = React.useState("");
  const m = useMutation({
    mutationFn: () => api.post<{ message: string }>("/reports", { target_type: targetType, target_id: targetId, reason, details: details || null }),
    onSuccess: (r) => { toast.success(r.message); setOpen(false); },
  });
  return (
    <>
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)}><Flag /> Report</Button>
      <Dialog open={open} onOpenChange={setOpen} title="Report content" description="An administrator will review your report."
        footer={<><Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button><Button loading={m.isPending} onClick={() => m.mutate()}>Submit report</Button></>}>
        <div className="space-y-4">
          <Field label="Reason" required>
            <Select value={reason} onChange={(e) => setReason(e.target.value)}>
              <option value="misleading">Misleading or fake</option><option value="scam">Possible scam or fee request</option>
              <option value="discriminatory">Discriminatory content</option><option value="inappropriate">Inappropriate content</option>
              <option value="spam">Spam</option><option value="other">Other</option>
            </Select>
          </Field>
          <Field label="Details (optional)"><Textarea value={details} onChange={(e) => setDetails(e.target.value)} maxLength={2000} /></Field>
        </div>
      </Dialog>
    </>
  );
}
