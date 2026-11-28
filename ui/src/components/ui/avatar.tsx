import { useState } from "react";
import { cn } from "@/lib";

/** Round photo with initials fallback. */
export function Avatar({ src, name, className }: { src?: string | null; name: string; className?: string }) {
  const urls = [src].filter((u): u is string => !!u);
  const [failed, setFailed] = useState<string[]>([]);
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");
  const base = cn("bg-muted text-muted-foreground inline-flex size-9 shrink-0 items-center justify-center overflow-hidden rounded-full text-xs font-medium", className);
  const url = urls.find((u) => !failed.includes(u));
  if (url)
    return <img key={url} src={url} alt={name} loading="lazy" decoding="async" className={cn(base, "object-cover")} onError={() => setFailed((f) => [...f, url])} />;
  return (
    <span className={base} role="img" aria-label={name}>
      {initials || "?"}
    </span>
  );
}
