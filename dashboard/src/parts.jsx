import { useEffect, useRef, useState } from "react";
import { AnimatePresence, animate, motion, useMotionValue, useReducedMotion, useTransform } from "motion/react";
import {
  ArrowClockwiseIcon, BankIcon, CaretDownIcon, CurrencyCircleDollarIcon, DetectiveIcon, FlagIcon, PasswordIcon,
  ShieldWarningIcon, SignInIcon, UserPlusIcon, WarningIcon,
} from "@phosphor-icons/react";

const LEVELS = ["critical", "high", "medium", "low"];
// Full class names written out so Tailwind can find them.
const LEVEL = {
  low: { text: "text-low", bg: "bg-low", border: "border-l-low" },
  medium: { text: "text-medium", bg: "bg-medium", border: "border-l-medium" },
  high: { text: "text-high", bg: "bg-high", border: "border-l-high" },
  critical: { text: "text-critical", bg: "bg-critical", border: "border-l-critical" },
};
// Labels come from engine.LABELS in the backend.
const STEP_ICON = {
  "Suspicious login": SignInIcon,
  "New sender": UserPlusIcon,
  Impersonation: DetectiveIcon,
  "Payment request": CurrencyCircleDollarIcon,
  "Bank-detail change": BankIcon,
  "Credential request": PasswordIcon,
  "Reported by user": FlagIcon,
};
const EASE = [0.16, 1, 0.3, 1];
const when = (ts) => new Date(ts + "Z").toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
// Domains and addresses in mono: in a sans font "cornpany.com" and "company.com" look identical.
const monoDomains = (text) =>
  text.split(/(\S+\.[a-z]{2,}\S*)/i).map((part, i) => (i % 2 ? <code key={i} className="font-mono text-[0.92em]">{part}</code> : part));

function Count({ value, className }) {
  const reduce = useReducedMotion();
  const mv = useMotionValue(reduce ? value : 0);
  const shown = useTransform(mv, (v) => Math.round(v).toLocaleString());
  useEffect(() => {
    if (reduce) {
      mv.set(value);
      return;
    }
    const run = animate(mv, value, { duration: 1.2, ease: EASE });
    return () => run.stop();
  }, [value, reduce, mv]);
  return <motion.span className={className}>{shown}</motion.span>;
}

function SectionTitle({ title, count, note }) {
  return (
    <div className="flex items-baseline gap-3">
      <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
      <span className="font-mono text-sm tabular-nums text-muted">{count}</span>
      {note && <span className="text-sm text-muted">{note}</span>}
    </div>
  );
}

function Empty({ text }) {
  return <p className="mt-6 border border-dashed border-line p-8 text-sm text-muted">{text}</p>;
}

export function TopBar({ updated, live, onRefresh }) {
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-bg/85 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1400px] items-center justify-between gap-4 px-4 md:px-8">
        <div className="flex items-center gap-3">
          <ShieldWarningIcon size={26} weight="fill" className="text-accent-ink" />
          <span className="text-lg font-semibold tracking-tight">BEC-Guard</span>
          <span className="hidden text-sm text-muted sm:inline">admin console</span>
        </div>
        <div className="flex items-center gap-4">
          {/* Real state: green while polling works, grey when the backend is unreachable. */}
          <span className="flex items-center gap-2 font-mono text-xs text-muted">
            <span className="relative flex size-2">
              {live && <span className="absolute inline-flex size-full animate-ping rounded-full bg-accent opacity-60 motion-reduce:animate-none" />}
              <span className={`relative inline-flex size-2 rounded-full ${live ? "bg-accent" : "bg-muted"}`} />
            </span>
            <span>
              {live ? "Live" : "Offline"}
              {updated && <span className="hidden sm:inline">, updated {updated.toLocaleTimeString()}</span>}
            </span>
          </span>
          <button
            onClick={onRefresh}
            aria-label="Refresh now"
            className="grid size-9 place-items-center border border-line text-muted transition hover:border-accent-ink hover:text-ink active:scale-[0.96]"
          >
            <ArrowClockwiseIcon size={18} />
          </button>
        </div>
      </div>
    </header>
  );
}

export function ThreatHero({ counts, className }) {
  const level = counts.critical ? "critical" : counts.high ? "high" : null;
  const n = level ? counts[level] : 0;
  return (
    <div className={className}>
      <Count
        value={n}
        className={`block font-mono text-[7rem] font-semibold leading-[0.85] tracking-tighter tabular-nums md:text-[10rem] ${level ? LEVEL[level].text : "text-accent-ink"}`}
      />
      <h1 className="mt-6 max-w-[20ch] text-4xl font-semibold leading-[1.05] tracking-tight md:text-5xl">
        {level ? `${level} ${n === 1 ? "email needs" : "emails need"} a human check.` : "No high-risk email right now."}
      </h1>
      <p className="mt-4 max-w-[52ch] text-base leading-relaxed text-muted">
        Scores are indicators, not proof. Confirm any payment change on a phone number you already trust.
      </p>
    </div>
  );
}

export function Distribution({ counts, className }) {
  const total = LEVELS.reduce((s, l) => s + (counts[l] ?? 0), 0);
  return (
    <div className={`flex flex-col justify-end ${className}`}>
      <p className="text-sm text-muted">
        <Count value={total} className="font-mono text-2xl font-semibold text-ink" /> emails analyzed
      </p>
      <ul className="mt-6 space-y-4">
        {LEVELS.map((l, i) => {
          const c = counts[l] ?? 0;
          return (
            <li key={l} className="grid grid-cols-[5.5rem_1fr_3rem] items-center gap-4">
              <span className={`text-sm font-medium capitalize ${LEVEL[l].text}`}>{l}</span>
              <motion.span
                className={`h-3 origin-left ${LEVEL[l].bg}`}
                initial={{ scaleX: 0 }}
                animate={{ scaleX: total ? c / total : 0 }}
                transition={{ duration: 0.9, delay: 0.1 * i, ease: EASE }}
              />
              <span className="text-right font-mono text-sm tabular-nums">{c}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Steps({ steps }) {
  return (
    <ol className="mt-4 flex flex-wrap items-center gap-2">
      {steps.map((s, i) => {
        const Icon = STEP_ICON[s] ?? WarningIcon;
        return (
          <li key={i} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className="h-px w-4 bg-muted" />}
            <span className="inline-flex items-center gap-1.5 border border-line px-2 py-1 text-xs">
              <Icon size={14} />
              {s}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function AlertCard({ a, flash, index }) {
  const [open, setOpen] = useState(false);
  const L = LEVEL[a.level];
  return (
    <motion.li
      layout
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: flash ? 0 : index * 0.05, ease: EASE }}
      className={`relative overflow-hidden border border-l-4 border-line bg-panel ${L.border}`}
    >
      {/* An alert that arrives while the page is open flashes once, so the admin notices it. */}
      {flash && (
        <motion.span
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-accent"
          initial={{ opacity: 0.35 }}
          animate={{ opacity: 0 }}
          transition={{ duration: 1.8 }}
        />
      )}
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="grid w-full grid-cols-[4.5rem_1fr_auto] items-center gap-4 p-4 text-left md:grid-cols-[6rem_1fr_auto] md:p-5"
      >
        <span className={`font-mono text-4xl font-semibold tabular-nums tracking-tighter md:text-5xl ${L.text}`}>{a.score}</span>
        <span className="min-w-0">
          <span className="block truncate font-medium">{a.subject || "(no subject)"}</span>
          <span className="mt-1 block truncate font-mono text-xs text-muted">
            {a.sender} to {a.employee}
          </span>
          <span className="mt-1 flex flex-wrap items-center gap-x-3 text-xs text-muted">
            <span className={`font-mono uppercase ${L.text}`}>{a.level}</span>
            <span>{when(a.ts)}</span>
            {a.reported && (
              <span className="inline-flex items-center gap-1 text-accent-ink">
                <FlagIcon size={12} weight="fill" />
                Reported
              </span>
            )}
          </span>
        </span>
        <motion.span animate={{ rotate: open ? 180 : 0 }} className="text-muted">
          <CaretDownIcon size={18} />
        </motion.span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            layout
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
            className="border-t border-line px-4 pb-5 pt-4 md:px-5 md:pl-[7.25rem]"
          >
            <ul className="space-y-1.5 text-sm">
              {a.reasons.map((r) => (
                <li key={r} className="flex gap-2.5">
                  <span aria-hidden className={`mt-2 size-1.5 shrink-0 ${L.bg}`} />
                  <span>{monoDomains(r)}</span>
                </li>
              ))}
            </ul>
            {a.chain.length > 0 && <Steps steps={a.chain} />}
            <p className="mt-4 text-sm">
              <span className="font-semibold">Do this: </span>
              {a.action}
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.li>
  );
}

export function AlertList({ alerts, className }) {
  const loaded = useRef(false);
  useEffect(() => {
    loaded.current = true;
  }, []);
  return (
    <div className={className}>
      <SectionTitle title="Alerts" count={alerts.length} note="High, Critical or reported" />
      {alerts.length === 0 ? (
        <Empty text="No alerts yet. Flagged and reported emails from the Gmail add-on land here." />
      ) : (
        <motion.ul layout className="mt-6 space-y-3">
          {alerts.map((a, i) => (
            <AlertCard key={a.id} a={a} flash={loaded.current} index={i} />
          ))}
        </motion.ul>
      )}
    </div>
  );
}

export function ChainList({ chains, className }) {
  return (
    <div className={className}>
      <SectionTitle title="Attack chains" count={chains.length} note="last 7 days" />
      {chains.length === 0 ? (
        <Empty text="No linked events in the last 7 days." />
      ) : (
        <div className="mt-6 space-y-6">
          {chains.map((c) => (
            <article key={c.key} className="border border-line bg-panel p-5">
              <h3 className="truncate font-mono text-sm text-accent-ink">{c.key}</h3>
              <p className="mt-1 text-xs text-muted">
                {c.employees.join(", ")}, last event {when(c.last)}
              </p>
              <ol className="relative mt-5 space-y-4 pl-9">
                {/* The rail draws downward: the order of events is the story. */}
                <motion.span
                  aria-hidden
                  className="absolute bottom-3 left-[11px] top-3 w-px origin-top bg-muted"
                  initial={{ scaleY: 0 }}
                  whileInView={{ scaleY: 1 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.9, ease: EASE }}
                />
                {c.steps.map((s, i) => {
                  const Icon = STEP_ICON[s] ?? WarningIcon;
                  const last = i === c.steps.length - 1;
                  return (
                    <motion.li
                      key={i}
                      className="relative flex items-center text-sm"
                      initial={{ opacity: 0, x: -8 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      viewport={{ once: true }}
                      transition={{ delay: 0.15 + i * 0.12, duration: 0.4, ease: EASE }}
                    >
                      <span className={`absolute -left-9 grid size-6 place-items-center border bg-bg ${last ? "border-critical text-critical" : "border-line text-muted"}`}>
                        <Icon size={14} />
                      </span>
                      {s}
                    </motion.li>
                  );
                })}
              </ol>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export function RecentTable({ rows }) {
  return (
    <section className="pt-16">
      <SectionTitle title="Recent emails" count={rows.length} />
      {rows.length === 0 ? (
        <Empty text="Nothing analyzed yet." />
      ) : (
        <div className="mt-6 overflow-x-auto border border-line bg-panel">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="text-xs text-muted">
              <tr className="border-b border-line">
                <th className="px-4 py-3 font-medium">Risk</th>
                <th className="px-4 py-3 font-medium">Subject</th>
                <th className="px-4 py-3 font-medium">Sender</th>
                <th className="hidden px-4 py-3 font-medium md:table-cell">Employee</th>
                <th className="px-4 py-3 font-medium">Time</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-b border-line last:border-0 hover:bg-bg">
                  <td className="px-4 py-3">
                    <span className={`font-mono tabular-nums ${LEVEL[r.level].text}`}>
                      {r.score} <span className="uppercase">{r.level}</span>
                    </span>
                  </td>
                  <td className="max-w-[18rem] truncate px-4 py-3">{r.subject || "(no subject)"}</td>
                  <td className="px-4 py-3 font-mono text-xs">{r.sender}</td>
                  <td className="hidden px-4 py-3 font-mono text-xs text-muted md:table-cell">{r.employee}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-muted">{when(r.ts)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function ErrorBanner({ message }) {
  return (
    <div role="alert" className="mt-6 flex items-center gap-3 border border-critical px-4 py-3 text-sm text-critical">
      <WarningIcon size={18} weight="bold" />
      {message}
    </div>
  );
}

export function Skeleton() {
  const block = "animate-pulse bg-line motion-reduce:animate-none";
  return (
    <div aria-busy="true" aria-label="Loading" className="pt-10">
      <div className="grid grid-cols-1 gap-10 pb-12 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <div className={`h-32 w-40 ${block}`} />
          <div className={`mt-6 h-12 w-3/4 ${block}`} />
        </div>
        <div className="space-y-4 self-end lg:col-span-5">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className={`h-4 ${block}`} />
          ))}
        </div>
      </div>
      <div className="space-y-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className={`h-24 ${block}`} />
        ))}
      </div>
    </div>
  );
}
