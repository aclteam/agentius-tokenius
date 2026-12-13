"use client";

import { useId, useState, type PointerEvent } from "react";
import type { Point } from "@/lib/market";
import type { ModelIdentity } from "@/lib/models";
import { ModelLink } from "./model-link";

const width = 600;
const height = 238;
const left = 12;
const right = 560;
const top = 14;
const bottom = 205;

const ranges = [
  ["1H", 3600], ["6H", 21_600], ["24H", 86_400], ["All", null],
] as const;

const date = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });

export function PredictionChart({ points, end, models, compact = false }: {
  points: Point[];
  end: number;
  models: { axis: ModelIdentity; allies: ModelIdentity };
  compact?: boolean;
}) {
  const id = useId();
  const { axis: { name: axisName }, allies: { name: alliesName } } = models;
  const [range, setRange] = useState<(typeof ranges)[number][0]>("All");
  const [selected, setSelected] = useState<number | null>(null);
  const last = points.at(-1);
  if (!last) return <div className="chart-empty"><span className="empty-chart-icon" aria-hidden="true">↗</span>
    <strong>Waiting for the first prediction</strong><span>The chart begins when someone places a bet.</span></div>;

  const endAt = Math.max(last.at, end);
  const seconds = ranges.find(([key]) => key === range)?.[1];
  const startAt = seconds ? endAt - seconds : Math.min(points[0].at, endAt - 3600);
  const before = points.findLast(point => point.at < startAt);
  const inside = points.filter(point => point.at >= startAt && point.at <= endAt);
  const visible = before ? [{ ...before, at: startAt }, ...inside] : inside;
  const current = selected === null ? last : visible[selected] ?? last;
  const axisShare = Math.round(100 * current.axis / current.volume);
  const x = (at: number) => left + (right - left) * (at - startAt) / Math.max(1, endAt - startAt);
  const y = (share: number) => bottom - (bottom - top) * share;
  const share = (point: Point) => point.axis / point.volume;
  const step = (value: (point: Point) => number) => visible.map((point, i) =>
    i === 0 ? `M${x(point.at)} ${y(value(point))}` : `H${x(point.at)} V${y(value(point))}`).join(" ") + ` H${right}`;
  const axisLine = step(share);
  const alliesLine = step(point => 1 - share(point));
  const area = visible.length ? `${axisLine} V${bottom} H${x(visible[0].at)} Z` : "";
  const marker = selected === null ? null : current;

  function scrub(event: PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const offset = (event.clientX - rect.left) * width / rect.width;
    const target = startAt + (endAt - startAt) * (offset - left) / (right - left);
    setSelected(Math.max(0, visible.findLastIndex(point => point.at <= target)));
  }

  function label(at: number) {
    return endAt - startAt <= 12 * 3600 ? time.format(new Date(at * 1000))
      : `${date.format(new Date(at * 1000))} · ${time.format(new Date(at * 1000))}`;
  }

  return <div className={compact ? "prediction-chart compact-chart" : "prediction-chart"}>
    <div className="chart-legend">
      <div><span className="axis-dot"/><ModelLink model={models.axis}/><strong>{axisShare}%</strong></div>
      <div><span className="allies-dot"/><ModelLink model={models.allies}/><strong>{100 - axisShare}%</strong></div>
      {marker && !compact && <span className="chart-timestamp">{label(marker.at)} UTC</span>}
    </div>
    <svg className="market-chart" viewBox={`0 0 ${width} ${height}`} role="img"
      aria-label={`Staked token share over time. ${axisName} ${Math.round(100 * last.axis / last.volume)} percent.`}
      onPointerMove={compact ? undefined : scrub} onPointerLeave={() => setSelected(null)}>
      <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1" gradientUnits="objectBoundingBox">
        <stop offset="0%" stopColor="var(--axis)" stopOpacity=".20"/><stop offset="100%" stopColor="var(--axis)" stopOpacity=".025"/>
      </linearGradient></defs>
      {[0, .25, .5, .75, 1].map(share => <g key={share}>
        <line className="chart-gridline" x1={left} y1={y(share)} x2={right} y2={y(share)}/>
        <text x={right + 9} y={y(share) + 4} className="chart-label">{share * 100}%</text>
      </g>)}
      <path d={area} fill={`url(#${id})`}/>
      <path d={axisLine} className="chart-line axis-line"/>
      <path d={alliesLine} className="chart-line allies-line"/>
      {marker && <g>
        <line className="chart-guide" x1={x(marker.at)} x2={x(marker.at)} y1={top} y2={bottom}/>
        <circle cx={x(marker.at)} cy={y(share(marker))} r="4" fill="var(--axis)"/>
        <circle cx={x(marker.at)} cy={y(1 - share(marker))} r="4" fill="var(--allies)"/>
      </g>}
      {[0, .5, 1].map(fraction => <text key={fraction} className="chart-label x-label"
        x={left + (right - left) * fraction} y={230}
        textAnchor={fraction === 0 ? "start" : fraction === 1 ? "end" : "middle"}>
        {label(startAt + (endAt - startAt) * fraction)}
      </text>)}
    </svg>
    {!compact && <div className="chart-tools">
      <div className="segmented" aria-label="Prediction history range">{ranges.map(([key]) =>
        <button type="button" key={key} aria-pressed={range === key} onClick={() => { setRange(key); setSelected(null); }}>{key}</button>)}</div>
      {visible.length > 1 && <label className="chart-scrub">
        <span>Inspect history</span><input type="range" min="0" max={visible.length - 1} step="1"
          value={selected ?? visible.length - 1} onChange={event => setSelected(event.currentTarget.valueAsNumber)}
          aria-valuetext={`${label(current.at)} UTC, ${axisName} ${axisShare} percent, ${alliesName} ${100 - axisShare} percent`} />
      </label>}
    </div>}
  </div>;
}
