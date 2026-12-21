import { useEffect, useMemo, useRef, useState } from "react";
import { Play, Pause } from "lucide-react";
import gsap from "gsap";
import { histogram } from "../lib/event-view.js";
import { timeLabel } from "../lib/api.js";

export default function ReplayTimeline({ events, onCutoff }) {
  const chart = useMemo(() => histogram(events), [events]);
  const last = events.length - 1;
  const [index, setIndex] = useState(last),
    [playing, setPlaying] = useState(false);
  const tween = useRef(null);
  useEffect(() => {
    tween.current?.kill();
    setIndex(last);
    setPlaying(false);
    onCutoff(null);
    return () => tween.current?.kill();
  }, [events]);
  function stop() {
    tween.current?.pause();
    setPlaying(false);
  }
  function choose(n) {
    stop();
    setIndex(n);
    onCutoff(Date.parse(events[n].time));
  }
  function toggle() {
    if (playing) {
      stop();
      return;
    }
    if (last < 1) return;
    const start = index >= last ? 0 : index;
    const point = { value: start };
    setIndex(start);
    onCutoff(Date.parse(events[start].time));
    setPlaying(true);
    let previous = start;
    tween.current = gsap.to(point, {
      value: last,
      duration: Math.max(2, (12 * (last - start)) / last),
      ease: "none",
      snap: { value: 1 },
      onUpdate: () => {
        const n = Math.round(point.value);
        if (n !== previous) {
          previous = n;
          setIndex(n);
          onCutoff(Date.parse(events[n].time));
        }
      },
      onComplete: () => {
        setPlaying(false);
        onCutoff(null);
      },
    });
  }
  const position = events[index] ? Date.parse(events[index].time) : chart.end;
  const x =
    42 +
    (chart.end === chart.start
      ? 0
      : (position - chart.start) / (chart.end - chart.start)) *
      1118;
  return (
    <section className="timeline-panel" data-enter>
      <div className="timeline-title">
        <h2>Event volume</h2>
        <span>UTC · {events.length} indexed records</span>
      </div>
      <svg
        viewBox="0 0 1200 155"
        preserveAspectRatio="none"
        className="volume-chart"
        role="img"
        aria-label="Actual indexed event volume over time"
      >
        <line x1="42" y1="112" x2="1164" y2="112" className="chart-axis" />
        {[0, 1, 2].map((n) => (
          <g key={n}>
            <text x="30" y={113 - n * 43} textAnchor="end">
              {Math.round((chart.max * n) / 2)}
            </text>
            <line
              x1="36"
              y1={112 - n * 43}
              x2="42"
              y2={112 - n * 43}
              className="chart-axis"
            />
          </g>
        ))}
        {chart.bins.map((bin, i) => (
          <rect
            key={i}
            x={43 + (i * 1118) / chart.bins.length}
            y={112 - (bin.count / Math.max(1, chart.max)) * 86}
            width={1118 / chart.bins.length - 2}
            height={(bin.count / Math.max(1, chart.max)) * 86}
            className="event-bar"
          >
            <title>
              {bin.count} events from {new Date(bin.start).toISOString()}
            </title>
          </rect>
        ))}
        {chart.bins
          .filter((_, i) => i % 5 === 0)
          .map((bin, i) => (
            <text key={i} x={42 + (i * 5 * 1118) / chart.bins.length} y="138">
              {new Date(bin.start).toISOString().slice(11, 16)}
            </text>
          ))}
        <line x1={x} y1="17" x2={x} y2="113" className="playhead" />
      </svg>
      <div className="replay-controls">
        <button className="replay-button" onClick={toggle} disabled={last < 1}>
          {playing ? <Pause size={15} /> : <Play size={15} />}{" "}
          {playing ? "Pause replay" : "Replay timeline"}
        </button>
        <span className="mono">
          {events[index] ? timeLabel(events[index].time) : "—"}
        </span>
        <input
          type="range"
          aria-label="Replay position"
          min="0"
          max={Math.max(0, last)}
          value={Math.max(0, index)}
          onChange={(e) => choose(Number(e.target.value))}
        />
        <span className="mono">{chart.end ? timeLabel(chart.end) : "—"}</span>
      </div>
    </section>
  );
}
