import type { ComponentProps } from "react";
import { cn } from "@/lib";
import { fieldClass } from "./input";

/** Native select, styled. Pass <option> children. */
export function Select({ className, ...props }: ComponentProps<"select">) {
  return <select className={cn(fieldClass, "h-10 cursor-pointer pr-8", className)} {...props} />;
}
