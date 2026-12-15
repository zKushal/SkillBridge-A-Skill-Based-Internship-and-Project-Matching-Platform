import { describe, expect, it } from "vitest";
import { label, money, passwordProblems, scoreTone, fmtDate } from "@/lib/utils";

describe("label", () => {
  it("humanizes snake_case enum values", () => {
    expect(label("pending_review")).toBe("Pending Review");
    expect(label(null)).toBe("");
  });
});

describe("passwordProblems (mirrors backend policy)", () => {
  it("rejects short passwords", () => expect(passwordProblems("Ab1!")).toContain("at least 10 characters"));
  it("requires 3 character classes", () => expect(passwordProblems("alllowercaseletters")).toHaveLength(1));
  it("accepts a strong password", () => expect(passwordProblems("Correct-Horse-42")).toEqual([]));
});

describe("scoreTone", () => {
  it("maps score ranges to tones", () => {
    expect(scoreTone(90)).toBe("green");
    expect(scoreTone(60)).toBe("amber");
    expect(scoreTone(10)).toBe("red");
    expect(scoreTone(null)).toBe("gray");
  });
});

describe("money / fmtDate", () => {
  it("formats ranges", () => expect(money(1000, 2000, "NPR", "monthly")).toMatch(/NPR 1,000–2,000 \/ monthly/));
  it("returns empty when no amount", () => expect(money(null, null, "USD")).toBe(""));
  it("handles invalid dates", () => expect(fmtDate("not a date")).toBe("—"));
});
