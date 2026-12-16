import type { ReactNode } from "react";

function isMetricLine(line: string) {
  return /^[A-Za-z][A-Za-z0-9 /-]{1,40}:\s*.+$/.test(line);
}

export function BriefDocument({ brief }: { brief: string }) {
  const lines = brief.split(/\r?\n/);
  const nodes: ReactNode[] = [];
  let list: string[] = [];
  let metrics: { label: string; value: string }[] = [];

  function flushList() {
    if (!list.length) return;
    nodes.push(
      <ul key={`list-${nodes.length}`} className="space-y-2">
        {list.map((item, i) => (
          <li
            key={i}
            className="flex gap-2.5 text-sm leading-relaxed text-navy"
          >
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    );
    list = [];
  }

  function flushMetrics() {
    if (!metrics.length) return;
    nodes.push(
      <dl
        key={`metrics-${nodes.length}`}
        className="grid gap-2 sm:grid-cols-2"
      >
        {metrics.map((row) => (
          <div
            key={`${row.label}-${row.value}`}
            className="flex items-baseline justify-between gap-3 rounded-lg border border-border bg-surface/60 px-3 py-2"
          >
            <dt className="text-sm text-muted-foreground">{row.label}</dt>
            <dd className="text-sm font-semibold tabular-nums text-navy">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>
    );
    metrics = [];
  }

  lines.forEach((raw, index) => {
    const line = raw.trim();
    if (!line) {
      flushList();
      flushMetrics();
      return;
    }
    if (line.startsWith("- ")) {
      flushMetrics();
      list.push(line.slice(2));
      return;
    }
    flushList();
    if (isMetricLine(line)) {
      const split = line.indexOf(":");
      metrics.push({
        label: line.slice(0, split).trim(),
        value: line.slice(split + 1).trim(),
      });
      return;
    }
    flushMetrics();
    if (/^[A-Z0-9][A-Z0-9\s&/-]{2,}$/.test(line) && line.length < 40) {
      nodes.push(
        <p
          key={`kicker-${index}`}
          className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-deep"
        >
          {line}
        </p>
      );
      return;
    }
    const isTitle = index < 4 && line.length < 60 && !line.includes(":");
    nodes.push(
      isTitle ? (
        <h2 key={`title-${index}`} className="text-lg font-semibold text-navy">
          {line}
        </h2>
      ) : (
        <p
          key={`p-${index}`}
          className={
            line.endsWith(":")
              ? "pt-1 text-sm font-semibold text-navy"
              : "text-sm leading-relaxed text-navy"
          }
        >
          {line}
        </p>
      )
    );
  });
  flushList();
  flushMetrics();

  return <div className="space-y-4">{nodes}</div>;
}
