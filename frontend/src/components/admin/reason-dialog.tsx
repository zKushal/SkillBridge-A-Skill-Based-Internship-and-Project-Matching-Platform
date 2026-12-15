"use client";
import * as React from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";

/** Asks an administrator for a written reason before an action; the reason is stored in the audit trail. */
export function ReasonDialog({ open, onOpenChange, title, description, required = true, minLength = 3, confirmLabel = "Confirm", destructive, loading, error, onConfirm, withNotes }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: React.ReactNode; required?: boolean; minLength?: number;
  confirmLabel?: string; destructive?: boolean; loading?: boolean; error?: string | null; onConfirm: (reason: string, notes: string) => void; withNotes?: boolean;
}) {
  const [reason, setReason] = React.useState("");
  const [notes, setNotes] = React.useState("");
  React.useEffect(() => { if (open) { setReason(""); setNotes(""); } }, [open]);
  const ok = !required || reason.trim().length >= minLength;
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={title} description={description}
      footer={<><Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button><Button variant={destructive ? "destructive" : "default"} disabled={!ok} loading={loading} onClick={() => onConfirm(reason.trim(), notes.trim())}>{confirmLabel}</Button></>}>
      <div className="space-y-3">
        {error && <Alert tone="red">{error}</Alert>}
        <Field label={required ? "Reason (shared with the affected user and kept in the audit log)" : "Reason (optional)"}>
          <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus />
        </Field>
        {withNotes && <Field label="Internal review notes (admins only)"><Textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>}
      </div>
    </Dialog>
  );
}
