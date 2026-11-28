import { cn } from "@/lib";

export function Spinner({ className }: { className?: string }) {
  return <span role="status" aria-label="Loading" className={cn("border-border border-t-primary inline-block size-5 animate-spin rounded-full border-2", className)} />;
}
