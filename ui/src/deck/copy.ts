// Marketing copy (spec 0.7): <name>.deft.md when it exists, else <name>.draft.md.
// Sources: submission/copy/*.md, and ui/src/deck/*.md for the deck copy. Vite inlines them at build time.
const files = import.meta.glob<string>(["../../../submission/copy/*.md", "./*.md"], { query: "?raw", import: "default", eager: true });

const find = (name: string, kind: "deft" | "draft") => Object.entries(files).find(([p]) => p.endsWith(`/${name}.${kind}.md`))?.[1];

/** The text under "## Text" of a copy file, up to the next "## " heading. */
export function copyText(name: string): string {
  const md = find(name, "deft") ?? find(name, "draft") ?? "";
  const m = md.match(/^## Text[ \t]*\n([\s\S]*?)(?=^## |(?![\s\S]))/m);
  return (m?.[1] ?? "").trim();
}

/** "### key" blocks inside the text of a copy file. */
export function copyBlocks(name: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of copyText(name).split(/^### /m).slice(1)) {
    const nl = part.indexOf("\n");
    const key = (nl < 0 ? part : part.slice(0, nl)).trim();
    out[key] = nl < 0 ? "" : part.slice(nl + 1).trim();
  }
  return out;
}

/** Paragraphs of a text, split on blank lines. */
export const paragraphs = (s: string) => s.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);

/** Fill {{placeholders}}. A missing value stays visible as {{name}}, so the export check catches it. */
export const fill = (s: string, vars: Record<string, string>) => s.replace(/\{\{(\w+)\}\}/g, (all, k: string) => vars[k] ?? all);

/** "- Label: url" lines of a copy block as [label, url] pairs. */
export const linkLines = (s: string) =>
  s.split("\n").flatMap((l) => {
    const m = l.match(/^-\s*([^:]+):\s*(\S+)$/);
    return m ? [[m[1]!, m[2]!] as [string, string]] : [];
  });
