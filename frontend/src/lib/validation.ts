import { z } from "zod";
import { passwordProblems } from "./utils";

export const passwordField = z.string().superRefine((v, ctx) => {
  const p = passwordProblems(v);
  if (p.length) ctx.addIssue({ code: "custom", message: `Password needs ${p.join(" and ")}` });
});

export const optionalUrl = z.string().trim().refine((v) => !v || /^https?:\/\/\S+\.\S+/.test(v), "Enter a full URL starting with https://").optional();
