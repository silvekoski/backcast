import type { ComponentProps } from "react";
import { cn } from "@/lib";

export const fieldClass =
  "w-full rounded-xl border bg-card px-3 text-base sm:text-sm shadow-[0_1px_2px_rgb(16_24_40/0.05)] outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-primary focus-visible:ring-4 focus-visible:ring-primary/15 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-bad";

export function Input({ className, ...props }: ComponentProps<"input">) {
  return <input className={cn(fieldClass, "h-10", className)} {...props} />;
}
