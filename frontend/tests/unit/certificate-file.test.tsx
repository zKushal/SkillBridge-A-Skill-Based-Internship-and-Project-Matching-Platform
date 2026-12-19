import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CertificateFile, certificateFileProblem, formatSize } from "@/components/student/certificate-file";

const MB = 1024 * 1024;

describe("certificateFileProblem", () => {
  it("accepts images and PDFs within the limit", () => {
    expect(certificateFileProblem({ name: "cert.PNG", size: 2 * MB })).toBeNull();
    expect(certificateFileProblem({ name: "cert.jpeg", size: 100 })).toBeNull();
    expect(certificateFileProblem({ name: "cert.webp", size: 100 })).toBeNull();
    expect(certificateFileProblem({ name: "cert.pdf", size: 9 * MB })).toBeNull();
  });
  it("gives friendly messages for other types, empty and big files", () => {
    expect(certificateFileProblem({ name: "cert.docx", size: 10 })).toMatch(/JPG, PNG, WEBP or PDF/);
    expect(certificateFileProblem({ name: "cert", size: 10 })).toMatch(/JPG, PNG, WEBP or PDF/);
    expect(certificateFileProblem({ name: "cert.png", size: 0 })).toMatch(/empty/);
    expect(certificateFileProblem({ name: "cert.pdf", size: 11 * MB })).toMatch(/under 10 MB/);
  });
  it("formats sizes", () => {
    expect(formatSize(2048)).toBe("2 KB");
    expect(formatSize(1.5 * MB)).toBe("1.5 MB");
  });
});

function wrap(ui: React.ReactNode) {
  return render(<QueryClientProvider client={new QueryClient()}>{ui}</QueryClientProvider>);
}

describe("CertificateFile", () => {
  it("offers an upload button when there is no file", () => {
    wrap(<CertificateFile cert={{ id: "c1" }} onChanged={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Upload certificate" })).toBeInTheDocument();
    expect(screen.getByText(/JPG, PNG, WEBP or PDF/)).toBeInTheDocument();
  });
  it("shows the saved image with replace and remove, and asks before removing", () => {
    wrap(<CertificateFile cert={{ id: "c1", file_id: "f1", file_name: "aws.png", file_has_preview: true, file_size_bytes: 4096 }} onChanged={vi.fn()} />);
    expect(screen.getByAltText("Certificate")).toHaveAttribute("src", expect.stringContaining("/uploads/f1?thumb=true"));
    expect(screen.getByText("aws.png")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Replace" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(screen.getByText("Remove this file?")).toBeInTheDocument();
  });
  it("previews a chosen PDF before saving", () => {
    wrap(<CertificateFile cert={{ id: "c1" }} onChanged={vi.fn()} />);
    const file = new File(["%PDF-1.4"], "cert.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Choose certificate file"), { target: { files: [file] } });
    expect(screen.getByText("cert.pdf")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save certificate" })).toBeInTheDocument();
  });
});
