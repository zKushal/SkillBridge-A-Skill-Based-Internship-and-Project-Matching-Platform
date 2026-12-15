import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ScoreBadge, StatusBadge, Pagination } from "@/components/ui/misc";
import { ReasonDialog } from "@/components/admin/reason-dialog";
import { MatchBreakdown } from "@/components/opportunity/match-explanation";
import type { MatchExplanation } from "@/lib/types";

describe("badges", () => {
  it("renders status text without underscores", () => {
    render(<StatusBadge status="under_review" />);
    expect(screen.getByText("under review")).toBeInTheDocument();
  });
  it("shows a score", () => {
    render(<ScoreBadge score={82.5} eligible />);
    expect(screen.getByText(/83|82/)).toBeInTheDocument();
  });
});

describe("Pagination", () => {
  it("calls onPage", () => {
    const onPage = vi.fn();
    render(<Pagination page={1} pageSize={10} total={35} onPage={onPage} />);
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    expect(onPage).toHaveBeenCalledWith(2);
  });
});

describe("ReasonDialog", () => {
  it("requires a reason before confirming", () => {
    const onConfirm = vi.fn();
    render(<ReasonDialog open onOpenChange={() => {}} title="Suspend user" confirmLabel="Suspend" onConfirm={onConfirm} />);
    const btn = screen.getByRole("button", { name: "Suspend" });
    expect(btn).toBeDisabled();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Spam postings" } });
    expect(btn).not.toBeDisabled();
    fireEvent.click(btn);
    expect(onConfirm).toHaveBeenCalledWith("Spam postings", "");
  });
});

const m: MatchExplanation = {
  total_score: 71.4, required_score: 80, preferred_score: null, proficiency_score: 60, education_score: 100, preference_score: null,
  applied_weights: { required: 70.6, proficiency: 17.6, education: 11.8 },
  matched_skills: [{ skill: "React", kind: "required", type: "exact", student_skill: "React", proficiency_met: true, evidence: "project" }],
  partial_matches: [{ skill: "Next.js", kind: "required", type: "related", student_skill: "React", similarity: null, credit: 0.4, note: "related skill" }],
  missing_skills: [{ skill: "Docker", kind: "required", importance: 3, mandatory: false }], additional_skills: ["Figma"], is_eligible: true,
  eligibility_issues: [], explanation: ["You match 1 of 3 required skills exactly."], algorithm_version: "hybrid-1.0", semantic_used: false, calculated_at: new Date().toISOString(),
};

describe("MatchBreakdown", () => {
  it("explains matched, partial and missing skills", () => {
    render(<MatchBreakdown m={m} />);
    expect(screen.getAllByText("React").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Next\.js/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Docker/).length).toBeGreaterThan(0);
    expect(screen.getByText(/hybrid-1.0/)).toBeInTheDocument();
  });
});
