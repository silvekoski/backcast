import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib";

export const buttonVariants = cva(
  "inline-flex shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-xl text-sm font-medium whitespace-nowrap transition-colors duration-150 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        // Raised look: light-to-dark gradient, an inner top highlight and a ring one step darker than the fill.
        default:
          "text-primary-foreground border border-[color-mix(in_oklch,var(--primary)_80%,black)] bg-[linear-gradient(to_bottom,color-mix(in_oklch,var(--primary)_78%,white),var(--primary))] shadow-[inset_0_1px_0_rgb(255_255_255/0.35),0_1px_2px_rgb(16_24_40/0.12)] [text-shadow:0_1px_1px_rgb(0_0_0/0.12)] hover:brightness-105 active:brightness-95 active:shadow-[inset_0_1px_2px_rgb(0_0_0/0.15)] disabled:opacity-50",
        outline:
          "border bg-[linear-gradient(to_bottom,var(--card),var(--muted))] shadow-[inset_0_1px_0_white,0_1px_2px_rgb(16_24_40/0.05)] hover:brightness-[0.98] active:brightness-95",
        ghost: "text-muted-foreground hover:bg-muted hover:text-foreground active:bg-border",
      },
      size: { default: "h-10 px-3.5", sm: "h-9 px-2.5", icon: "size-10" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export function Button({
  className,
  variant,
  size,
  type = "button",
  ...props
}: ComponentProps<"button"> & VariantProps<typeof buttonVariants>) {
  return <button type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
