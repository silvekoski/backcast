import { TwinShot } from "@/cover/TwinShot";
import { copyBlocks, copyText, fill, paragraphs } from "@/deck/copy";
import { useDeckData } from "@/deck/data";
import { Fit } from "@/deck/Fit";
import { asset, cn } from "@/lib";

/** The kit wash on the muted lavender ground (moodboard: a white card on the kit wash). */
const BG =
  "radial-gradient(900px 600px at 15% 0%, color-mix(in oklch, var(--primary) 16%, transparent), transparent 70%) no-repeat, radial-gradient(900px 600px at 90% 10%, color-mix(in oklch, #8b6cf6 14%, transparent), transparent 70%) no-repeat, var(--muted)";

/** Split "{{median_lead_days}} days median lead time ..." into the big number and its label. */
function numberAndLabel(lines: string[], vars: Record<string, string>) {
  const m = lines.join(" ").match(/^(.*?\{\{median_lead_days\}\}\s*\S*)\s*([\s\S]*)$/);
  return m ? [fill(m[1]!, vars), fill(m[2]!, vars)] : ["", fill(lines.join(" "), vars)];
}

/**
 * Cover image (spec 15.5) at #/cover, 1600x1200. Social preview at #/cover?social=1, 1280x640.
 * Text comes from submission/copy/cover and social. The number comes from backtest.json.
 */
export function Cover() {
  const social = new URLSearchParams(window.location.hash.split("?")[1] ?? "").has("social");
  const state = useDeckData();
  const vars = state.status === "ready" ? state.data.vars : {};
  const [title = "Backcast", tagline = "", ...rest] = paragraphs(social ? (copyBlocks("social")["Image"] ?? "") : copyText("cover"));
  const [big, label] = numberAndLabel(rest, vars);
  const [value, unit] = (big ?? "").split(/\s+(.*)/);
  const [w, h] = social ? [1280, 640] : [1600, 1200];
  const status = state.status === "ready" || state.status === "loading" ? null : state.status === "missing" ? `${state.file} is missing` : `${state.file}: ${state.message}`;

  const num = (
    <div className={cn("flex flex-col", !social && "w-[640px] shrink-0 items-end text-right")}>
      <div className={cn("text-primary font-mono leading-none font-semibold tracking-[-0.03em] whitespace-nowrap tabular-nums", social ? "text-[72px]" : "text-[104px]")}>
        {status ?? (
          <>
            {value}
            {/* The unit in the sans face: a monospace space between number and unit reads as a gap. */}
            {unit && <span className="ml-[0.2em] font-sans text-[0.55em] font-medium tracking-normal">{unit}</span>}
          </>
        )}
      </div>
      <div className={cn("text-muted-foreground mt-[12px] leading-snug text-pretty", social ? "max-w-[520px] text-[24px]" : "text-[48px]")}>{label}</div>
    </div>
  );
  const name = (
    <h1 className={cn("font-rounded leading-[0.9] font-medium tracking-[-0.03em]", social ? "text-[120px]" : "text-[172px]")}>{title}</h1>
  );
  const tag = <p className={cn("leading-tight font-medium text-balance", social ? "mt-[12px] text-[34px]" : "mt-[20px] text-[50px]")}>{tagline}</p>;

  return (
    <div data-ready={state.status !== "loading" || undefined} data-status={state.status} className="[overflow-wrap:normal]">
      <Fit w={w} h={h}>
        {social ? (
          <div className="text-foreground flex size-full p-[32px]" style={{ background: BG }}>
            <div className="bg-card glow-soft grid flex-1 grid-cols-[1fr_1.05fr] grid-rows-[minmax(0,1fr)] gap-[32px] rounded-[36px] border p-[28px]">
              <div className="flex flex-col py-[16px] pl-[20px]">
                <img src={asset("backcast.svg")} alt="Backcast" className="h-[40px] w-auto self-start" />
                <div className="mt-auto">
                  {name}
                  {tag}
                </div>
                <div className="mt-[32px]">{num}</div>
              </div>
              <TwinShot className="rounded-[24px] bg-[linear-gradient(160deg,#eef0fd,#e7e2fb)]" />
            </div>
          </div>
        ) : (
          <div className="text-foreground flex size-full flex-col gap-[24px] p-[48px]" style={{ background: BG }}>
            <img src={asset("backcast.svg")} alt="Backcast" className="ml-[8px] h-[52px] w-auto self-start" />
            <div className="bg-card glow-soft flex min-h-0 flex-1 flex-col rounded-[44px] border p-[28px]">
              <TwinShot className="min-h-0 flex-1 rounded-[28px] bg-[linear-gradient(160deg,#eef0fd,#e7e2fb)]" />
              <div className="flex items-end justify-between gap-[48px] px-[36px] pt-[40px] pb-[28px]">
                <div>
                  {name}
                  {tag}
                </div>
                {num}
              </div>
            </div>
          </div>
        )}
      </Fit>
    </div>
  );
}
