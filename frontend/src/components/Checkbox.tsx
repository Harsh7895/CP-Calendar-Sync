// Labeled checkbox used for platform/contest-type/reminder toggles.
"use client";

import { InputHTMLAttributes } from "react";

interface Props extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
}

export function Checkbox({ label, className = "", ...props }: Props) {
  return (
    <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer select-none">
      <input
        type="checkbox"
        className={`h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 ${className}`}
        {...props}
      />
      {label}
    </label>
  );
}
