import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { ApiError, errorMessage, fieldErrorText } from "./api";

/** Map backend validation errors ({field, message}) onto react-hook-form fields; returns a general message. */
export function applyServerErrors<T extends FieldValues>(e: unknown, setError: UseFormSetError<T>, known: string[]): string | null {
  if (e instanceof ApiError && e.fieldErrors.length) {
    const rest: string[] = [];
    for (const fe of e.fieldErrors) {
      const name = fe.field.split(".").pop() || "";
      if (known.includes(name)) setError(name as Path<T>, { message: fe.message });
      else rest.push(fieldErrorText(fe));
    }
    return rest.length ? Array.from(new Set(rest)).join(" ") : null;
  }
  return errorMessage(e);
}
