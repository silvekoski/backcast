import { useEffect, useRef, useState } from "react";
import { Calendar, PlayCircle, StopCircle } from "@untitledui/icons";
import { Empty, ExtLink, Facts, Loaded, Quote, Section } from "@/components/app/bits";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { useData } from "@/lib/data";
import { date, daysBetween, human } from "@/lib/format";
import { Link } from "@/lib/router";
import { cn } from "@/lib";
import type { Case, CaseEvent } from "@/types/backcast";

const STEP_MS = 900;

// Event kind -> dot color. Tender and award are the outcome; the rest are the signals before it.
const KIND_COLOR: Record<string, string> = {
  tender: "var(--primary)",
  award: "var(--good)",
  construction: "var(--warn)",
};
const kindColor = (k: string) => KIND_COLOR[k] ?? "#8059e8";

const isNoodi = (c: Case) => /noodi/i.test(`${c.case_id} ${c.title}`);
const hasTender = (c: Case) => c.events.some((e) => e.kind === "tender");
// Short tab labels. The card shows the full title.
const SHORT: Record<string, string> = { noodi: "Noodi", fintims: "FINTIMS", "turku-microscope": "Turku", "fi-roadmap": "Forward list" };
// Noodi first, then the other cases with a tender, then the forward list.
const order = (c: Case) => (isNoodi(c) ? 0 : hasTender(c) ? 1 : 2);

/** Text with its URLs as links. */
function Linked({ text }: { text: string }) {
  return (
    <>
      {text.split(/(https?:\/\/[^\s)]+[^\s).,;'])/).map((part, i) => (i % 2 ? <ExtLink key={i} href={part} /> : part))}
    </>
  );
}

export function Cases({ id }: { id?: string }) {
  const state = useData("cases.json");
  return (
    <>
      <PageHeader icon={<Calendar />} title="Cases">
        <p className="text-muted-foreground max-w-3xl text-sm">
          Each deep case follows real public signals to a real tender. The forward list has no tender yet. Every event has a date, a source link and a quote. Press Replay to step through the events in date order.
        </p>
      </PageHeader>
      <Loaded state={state}>
        {(cases) =>
          cases.length === 0 ? (
            <Empty title="No cases yet" image="meetings" />
          ) : (
            <CaseList cases={[...cases].sort((a, b) => order(a) - order(b))} id={id} />
          )
        }
      </Loaded>
    </>
  );
}

function CaseList({ cases, id }: { cases: Case[]; id?: string }) {
  const current = cases.find((c) => c.case_id === id) ?? cases[0]!;
  return (
    <>
      {cases.length > 1 && (
        <nav aria-label="Cases" className="bg-muted flex max-w-full flex-wrap gap-1 self-start rounded-xl p-1">
          {cases.map((c) => (
            <Link
              key={c.case_id}
              to={`/cases/${encodeURIComponent(c.case_id)}`}
              aria-current={c === current ? "page" : undefined}
              title={c.title}
              className={cn(
                "text-muted-foreground flex h-8 shrink-0 items-center rounded-lg px-3 text-sm font-medium",
                c === current && "bg-card text-foreground shadow-sm",
              )}
            >
              {SHORT[c.case_id] ?? c.title}
            </Link>
          ))}
        </nav>
      )}
      <CaseDetail key={current.case_id} c={current} />
    </>
  );
}

function CaseDetail({ c }: { c: Case }) {
  const events = [...c.events].sort((a, b) => a.date.localeCompare(b.date));
  const [shown, setShown] = useState(events.length);
  const [playing, setPlaying] = useState(false);
  const listRef = useRef<HTMLOListElement>(null);

  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => setShown((n) => n + 1), STEP_MS);
    return () => clearInterval(t);
  }, [playing]);

  useEffect(() => {
    if (playing && shown >= events.length) setPlaying(false);
    if (playing) listRef.current?.querySelector(`[data-step="${shown - 1}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [shown, playing, events.length]);

  const replay = () => {
    if (playing) {
      setPlaying(false);
      setShown(events.length);
      return;
    }
    setShown(0);
    setPlaying(true);
  };

  const first = events[0];
  // The outcome comes after the first signal. In the Turku case the first event is the 2016 tender (the installed base) and the outcome is the 2026 direct award.
  const outcome = events.slice(1).find((e) => e.kind === "tender" || e.kind === "award");
  const cursor = playing ? events[shown - 1]?.date : undefined;

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Section
        className="glow-soft lg:col-span-2"
        title={c.title}
        actions={
          <Button onClick={replay} disabled={events.length === 0} variant={playing ? "outline" : "default"}>
            {playing ? <StopCircle /> : <PlayCircle />}
            {playing ? "Stop" : "Replay"}
          </Button>
        }
      >
        <p className="text-muted-foreground text-sm">{c.summary}</p>
        {events.length === 0 ? (
          <Empty title="This case has no events" image="meetings" />
        ) : (
          <>
            <TimeStrip events={events} shown={shown} cursor={cursor} />
            <ol ref={listRef} className="relative m-0 flex list-none flex-col gap-4 p-0 before:absolute before:top-2 before:bottom-2 before:left-[5px] before:w-px before:bg-border">
              {events.map((e, i) => (
                <EventItem key={i} e={e} step={i} prev={events[i - 1]} hidden={i >= shown} current={playing && i === shown - 1} />
              ))}
            </ol>
          </>
        )}
      </Section>

      <div className="flex flex-col gap-6">
        <Section title="Facts">
          <Facts
            items={[
              ["Buyer", c.buyer_name],
              ["Country", c.country],
              ["Lead time", c.lead_days != null ? `${c.lead_days} days from the first signal to the tender` : "n/a"],
              ["First event", first ? date(first.date) : "n/a"],
              outcome ? [human(outcome.kind), date(outcome.date)] : ["Tender", "n/a"],
              ["Events", String(events.length)],
              [
                "Playbooks",
                c.playbook_ids?.length ? (
                  <span className="flex flex-wrap gap-1">
                    {c.playbook_ids.map((p) => (
                      <Link key={p} to={`/playbooks/${encodeURIComponent(p)}`} className="text-primary font-mono text-xs hover:underline">
                        {p}
                      </Link>
                    ))}
                  </span>
                ) : (
                  "None"
                ),
              ],
              [
                "Building",
                c.building_id ? (
                  <Link to={`/buildings/${encodeURIComponent(c.building_id)}`} className="text-primary hover:underline">
                    Open the 3D twin
                  </Link>
                ) : (
                  "None"
                ),
              ],
            ]}
          />
        </Section>
        {c.corrections && c.corrections.length > 0 && (
          <Section title="Corrections">
            <p className="text-muted-foreground text-sm">Facts from the first brief that the sources did not confirm.</p>
            <ul className="m-0 flex list-disc flex-col gap-1 pl-5 text-sm">
              {c.corrections.map((x, i) => (
                <li key={i}>
                  <Linked text={x} />
                </li>
              ))}
            </ul>
          </Section>
        )}
      </div>
    </div>
  );
}

/** One dot per event on a date axis. During a replay a cursor marks the current date. */
function TimeStrip({ events, shown, cursor }: { events: CaseEvent[]; shown: number; cursor?: string }) {
  const t0 = Date.parse(events[0]!.date);
  const span = Math.max(1, Date.parse(events[events.length - 1]!.date) - t0);
  const x = (d: string) => `${((Date.parse(d) - t0) / span) * 100}%`;
  return (
    <div className="flex flex-col gap-1">
      <div className="relative mx-2 h-8" aria-hidden>
        <div className="bg-border absolute top-1/2 right-0 left-0 h-px" />
        {events.map((e, i) => (
          <span
            key={i}
            className={cn("absolute top-1/2 size-3 -translate-1/2 rounded-full border-2 border-white shadow transition-opacity duration-500", i >= shown && "opacity-20")}
            style={{ left: x(e.date), background: kindColor(e.kind) }}
          />
        ))}
        {cursor && <span className="bg-foreground absolute top-0 bottom-0 w-px transition-[left] duration-500" style={{ left: x(cursor) }} />}
      </div>
      <div className="text-muted-foreground flex justify-between font-mono text-xs">
        <span>{date(events[0]!.date)}</span>
        {cursor && <span className="text-foreground font-semibold">{date(cursor)}</span>}
        <span>{date(events[events.length - 1]!.date)}</span>
      </div>
    </div>
  );
}

function EventItem({ e, step, prev, hidden, current }: { e: CaseEvent; step: number; prev?: CaseEvent; hidden: boolean; current: boolean }) {
  const gap = prev ? daysBetween(prev.date, e.date) : null;
  return (
    <li data-step={step} className={cn("relative pl-6 transition-opacity duration-500", hidden && "opacity-25")}>
      <span
        aria-hidden
        className={cn("absolute top-1.5 left-0 size-[11px] rounded-full border-2 border-white shadow", current && "ring-primary/30 ring-4")}
        style={{ background: kindColor(e.kind) }}
      />
      <div className={cn("flex flex-col gap-1.5 rounded-xl p-2 -m-2", current && "bg-muted")}>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <time dateTime={e.date} className="font-mono font-medium">
            {date(e.date)}
          </time>
          <Badge>{human(e.kind)}</Badge>
          {e.verified === false && <Badge tone="warn">Not verified</Badge>}
          {gap !== null && gap > 0 && <span className="text-muted-foreground">+{gap} days</span>}
        </div>
        <p className="text-sm font-medium">{e.title}</p>
        {e.quote && <Quote text={e.quote} />}
        <div className="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
          <span>Source: {e.source}</span>
          {e.notice_ref && <span className="font-mono">Notice {e.notice_ref}</span>}
          {e.found_by && <span>Found by {e.found_by}</span>}
          <ExtLink href={e.url} />
        </div>
      </div>
    </li>
  );
}
