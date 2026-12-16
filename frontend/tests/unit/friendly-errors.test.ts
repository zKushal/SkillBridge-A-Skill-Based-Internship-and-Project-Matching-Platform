import { describe, expect, it } from "vitest";
import { z } from "zod";
import { ApiError, errorMessage, fieldErrorText } from "@/lib/api";
import { checkForm, type FieldDef } from "@/components/common/crud-section";
import "@/lib/validation";

describe("friendly error messages", () => {
  it("shows the server's sentences without field-name prefixes", () => {
    const err = new ApiError(422, "validation_error", "x", [
      { field: "institution", message: "Institution is required." },
      { field: "start_year", message: "Start year must be a year, like 2022." },
    ]);
    expect(errorMessage(err)).toBe("Institution is required. Start year must be a year, like 2022.");
  });

  it("adds a readable field name to bare messages", () => {
    expect(fieldErrorText({ field: "education.0.start_year", message: "not valid" })).toBe("Start year: not valid");
  });

  it("checks required boxes and numbers before saving", () => {
    const fields: FieldDef[] = [
      { name: "institution", label: "Institution", required: true },
      { name: "start_year", label: "Start year", type: "number", required: true },
      { name: "end_year", label: "End year", type: "number" },
      { name: "is_current", label: "Current", type: "checkbox" },
    ];
    expect(checkForm(fields, { institution: " ", start_year: "", end_year: "abc", is_current: false })).toEqual({
      institution: "Institution is required.",
      start_year: "Start year is required.",
      end_year: "End year must be a year, like 2022.",
    });
    expect(checkForm(fields, { institution: "TU", start_year: "2022", end_year: "" })).toEqual({});
  });

  it("gives zod checks plain wording by default", () => {
    const s = z.object({ name: z.string().min(2).max(5), email: z.email() });
    const r = s.safeParse({ name: "a", email: "nope" });
    expect(r.success).toBe(false);
    const msgs = r.error!.issues.map((i) => i.message);
    expect(msgs).toEqual(["Please use at least 2 characters.", "Please enter a valid email address, like name@example.com."]);
  });
});
