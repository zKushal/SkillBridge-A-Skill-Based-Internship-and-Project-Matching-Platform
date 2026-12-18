"use client";
import * as React from "react";
import { COUNTRIES, findCountryByCode, formatPhoneValue, parsePhoneValue } from "@/lib/countries";
import { Input, Select } from "@/components/ui/form";
import { cn } from "@/lib/utils";

export interface CountrySelectProps extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, "children"> {
  includeEmpty?: boolean;
  emptyLabel?: string;
}

export const CountrySelect = React.forwardRef<HTMLSelectElement, CountrySelectProps>(
  ({ includeEmpty = false, emptyLabel = "Select country", ...props }, ref) => (
    <Select ref={ref} {...props}>
      {includeEmpty && <option value="">{emptyLabel}</option>}
      {COUNTRIES.map((c) => (
        <option key={c.code} value={c.name}>
          {c.flag} {c.name}
        </option>
      ))}
    </Select>
  ),
);
CountrySelect.displayName = "CountrySelect";

export interface PhoneInputProps {
  id?: string;
  value?: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  defaultCountryName?: string;
  disabled?: boolean;
  className?: string;
  autoComplete?: string;
  "aria-invalid"?: boolean;
}

export function PhoneInput({
  id,
  value,
  onChange,
  onBlur,
  defaultCountryName = "Nepal",
  disabled,
  className,
  autoComplete = "tel-national",
  "aria-invalid": ariaInvalid,
}: PhoneInputProps) {
  const parsed = React.useMemo(() => parsePhoneValue(value, defaultCountryName), [value, defaultCountryName]);
  const [countryCode, setCountryCode] = React.useState(parsed.country.code);

  React.useEffect(() => {
    if (value && value.trim().startsWith("+")) {
      setCountryCode(parsed.country.code);
    }
  }, [value, parsed.country.code]);

  const activeCountry = React.useMemo(() => findCountryByCode(countryCode), [countryCode]);

  const handleCountryChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const nextCountry = findCountryByCode(e.target.value);
    setCountryCode(nextCountry.code);
    const trimmedDigits = parsed.nationalNumber.slice(0, nextCountry.maxDigits);
    onChange(formatPhoneValue(nextCountry.dialCode, trimmedDigits));
  };

  const handleNumberChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const digitsOnly = e.target.value.replace(/\D/g, "").slice(0, activeCountry.maxDigits);
    onChange(formatPhoneValue(activeCountry.dialCode, digitsOnly));
  };

  return (
    <div className={cn("flex gap-2", className)}>
      <Select
        aria-label="Country calling code"
        value={activeCountry.code}
        onChange={handleCountryChange}
        disabled={disabled}
        className="w-[130px] shrink-0"
      >
        {COUNTRIES.map((c) => (
          <option key={c.code} value={c.code}>
            {c.flag} {c.dialCode}
          </option>
        ))}
      </Select>
      <Input
        id={id}
        type="tel"
        inputMode="numeric"
        autoComplete={autoComplete}
        disabled={disabled}
        aria-invalid={ariaInvalid}
        maxLength={activeCountry.maxDigits}
        placeholder={activeCountry.example || "0".repeat(activeCountry.minDigits)}
        value={parsed.nationalNumber}
        onChange={handleNumberChange}
        onBlur={onBlur}
      />
    </div>
  );
}
