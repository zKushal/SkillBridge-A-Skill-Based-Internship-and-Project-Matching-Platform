import { z } from "zod";
import { passwordProblems } from "./utils";

/**
 * Plain-language defaults for every form check that has no message of its own,
 * instead of zod's "Too small: expected string to have >=2 characters".
 */
z.config({
  customError: (iss) => {
    const n = (k: "minimum" | "maximum") => Number((iss as unknown as Record<string, unknown>)[k]);
    switch (iss.code) {
      case "invalid_type":
        return iss.input === undefined || iss.input === null || iss.input === "" ? "This field is required."
          : iss.expected === "number" || iss.expected === "int" ? "Please enter a number." : "Please check this value.";
      case "too_small":
        if (iss.origin === "string") return n("minimum") <= 1 ? "This field is required." : `Please use at least ${n("minimum")} characters.`;
        if (iss.origin === "array" || iss.origin === "set") return `Please add at least ${n("minimum")}.`;
        return `Must be at least ${n("minimum")}.`;
      case "too_big":
        if (iss.origin === "string") return `Please use at most ${n("maximum")} characters.`;
        if (iss.origin === "array" || iss.origin === "set") return `Please add at most ${n("maximum")}.`;
        return `Must be at most ${n("maximum")}.`;
      case "invalid_format":
        return iss.format === "email" ? "Please enter a valid email address, like name@example.com."
          : iss.format === "url" ? "Please enter a full web address starting with https://" : "Please check the format of this value.";
      case "invalid_value":
        return "Please choose one of the options.";
      default:
        return undefined;
    }
  },
});

export const passwordField = z.string().superRefine((v, ctx) => {
  const p = passwordProblems(v);
  if (p.length) ctx.addIssue({ code: "custom", message: `Password needs ${p.join(" and ")}` });
});

export const optionalUrl = z.string().trim().refine((v) => !v || /^https?:\/\/\S+\.\S+/.test(v), "Enter a full URL starting with https://").optional();
