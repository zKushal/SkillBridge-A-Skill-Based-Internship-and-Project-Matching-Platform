"use client";
import * as React from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { FileText } from "lucide-react";
import { api, fileUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";

/** Certificates can be a photo/scan (JPG, PNG, WEBP) or the PDF the issuer sent. Mirrors the backend rules. */
export const CERTIFICATE_ACCEPT = ".jpg,.jpeg,.png,.webp,.pdf";
const ALLOWED_EXT = ["jpg", "jpeg", "png", "webp", "pdf"];
const IMAGE_MAX_MB = 10;
const PDF_MAX_MB = 10;

/** Returns a plain, friendly message when the file can't be used, or null when it is fine. */
export function certificateFileProblem(file: { name: string; size: number }): string | null {
  const ext = file.name.includes(".") ? file.name.split(".").pop()!.toLowerCase() : "";
  if (!ALLOWED_EXT.includes(ext)) return "Please choose a JPG, PNG, WEBP or PDF file for your certificate.";
  if (file.size === 0) return "That file looks empty. Please choose another one.";
  const maxMb = ext === "pdf" ? PDF_MAX_MB : IMAGE_MAX_MB;
  if (file.size > maxMb * 1024 * 1024) return `That file is too big. Please choose one under ${maxMb} MB.`;
  return null;
}

export function formatSize(bytes?: number | null): string {
  if (!bytes) return "";
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export type CertificateFileInfo = {
  id: string;
  file_id?: string | null;
  file_name?: string | null;
  file_content_type?: string | null;
  file_size_bytes?: number | null;
  file_has_preview?: boolean;
};

/** Upload, preview, replace and remove the certificate file of one certification. */
export function CertificateFile({ cert, onChanged }: { cert: CertificateFileInfo; onChanged: () => void }) {
  const input = React.useRef<HTMLInputElement>(null);
  const [picked, setPicked] = React.useState<File | null>(null);
  const [localUrl, setLocalUrl] = React.useState<string | null>(null);
  const [confirmRemove, setConfirmRemove] = React.useState(false);

  React.useEffect(() => () => { if (localUrl) URL.revokeObjectURL(localUrl); }, [localUrl]);

  const clearPicked = () => { setPicked(null); setLocalUrl(null); };

  const upload = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append("file", f); return api.post(`/certifications/${cert.id}/file`, fd); },
    onSuccess: () => { toast.success(cert.file_id ? "Certificate replaced" : "Certificate uploaded"); clearPicked(); onChanged(); },
  });
  const remove = useMutation({
    mutationFn: () => api.del(`/certifications/${cert.id}/file`),
    onSuccess: () => { toast.success("Certificate file removed"); setConfirmRemove(false); onChanged(); },
  });

  const onPick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    const problem = certificateFileProblem(f);
    if (problem) { toast.error(problem); return; }
    setPicked(f);
    setLocalUrl(f.type.startsWith("image/") ? URL.createObjectURL(f) : null);
    setConfirmRemove(false);
  };

  const hidden = <input ref={input} type="file" accept={CERTIFICATE_ACCEPT} className="hidden" aria-label="Choose certificate file" onChange={onPick} />;

  // A file was chosen: show it before saving.
  if (picked) {
    return (
      <div className="mt-2 rounded-md border border-slate-200 p-2">
        {hidden}
        <p className="mb-1 text-xs text-slate-500">Preview. Save to attach it to this certification.</p>
        <div className="flex items-center gap-3">
          {localUrl
            // eslint-disable-next-line @next/next/no-img-element
            ? <img src={localUrl} alt="Certificate preview" className="h-20 w-28 rounded border border-slate-200 object-cover" />
            : <FileText className="h-10 w-10 text-slate-400" aria-hidden />}
          <div className="min-w-0 text-sm">
            <p className="truncate font-medium">{picked.name}</p>
            <p className="text-xs text-slate-500">{formatSize(picked.size)}</p>
          </div>
        </div>
        <div className="mt-2 flex gap-2">
          <Button size="sm" loading={upload.isPending} onClick={() => upload.mutate(picked)}>Save certificate</Button>
          <Button size="sm" variant="ghost" disabled={upload.isPending} onClick={clearPicked}>Cancel</Button>
        </div>
      </div>
    );
  }

  // No file yet.
  if (!cert.file_id) {
    return (
      <div className="mt-2">
        {hidden}
        <Button size="sm" variant="outline" onClick={() => input.current?.click()}>Upload certificate</Button>
        <p className="mt-1 text-xs text-slate-500">JPG, PNG, WEBP or PDF, up to 10 MB.</p>
      </div>
    );
  }

  // A file is saved: preview with view, replace and remove.
  const href = fileUrl(cert.file_id);
  return (
    <div className="mt-2 flex flex-wrap items-center gap-3">
      {hidden}
      <a href={href} target="_blank" rel="noreferrer" className="shrink-0" title="Open certificate">
        {cert.file_has_preview
          // eslint-disable-next-line @next/next/no-img-element
          ? <img src={fileUrl(cert.file_id, { thumb: true })} alt="Certificate" className="h-20 w-28 rounded border border-slate-200 object-cover" />
          : <span className="flex h-20 w-28 items-center justify-center rounded border border-slate-200 bg-slate-50"><FileText className="h-8 w-8 text-slate-400" aria-hidden /></span>}
      </a>
      <div className="min-w-0 text-sm">
        <a href={href} target="_blank" rel="noreferrer" className="block truncate text-brand-700 hover:underline">{cert.file_name || "View certificate"}</a>
        {cert.file_size_bytes ? <p className="text-xs text-slate-500">{formatSize(cert.file_size_bytes)}</p> : null}
        <div className="mt-1 flex flex-wrap gap-2">
          {confirmRemove ? (
            <>
              <span className="self-center text-xs text-slate-600">Remove this file?</span>
              <Button size="sm" variant="destructive" loading={remove.isPending} onClick={() => remove.mutate()}>Yes, remove</Button>
              <Button size="sm" variant="ghost" disabled={remove.isPending} onClick={() => setConfirmRemove(false)}>Keep it</Button>
            </>
          ) : (
            <>
              <Button size="sm" variant="outline" onClick={() => input.current?.click()}>Replace</Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirmRemove(true)}>Remove</Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
