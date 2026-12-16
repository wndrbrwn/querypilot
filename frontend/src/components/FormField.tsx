import { forwardRef, useId, type InputHTMLAttributes } from "react";

import { Input } from "./ui/input";
import { Label } from "./ui/label";

interface FormFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export const FormField = forwardRef<HTMLInputElement, FormFieldProps>(
  ({ label, error, ...props }, ref) => {
    const id = useId();
    return (
      <div className="space-y-1">
        <Label htmlFor={id}>{label}</Label>
        <Input id={id} ref={ref} aria-invalid={error ? true : undefined} {...props} />
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
      </div>
    );
  },
);
FormField.displayName = "FormField";
