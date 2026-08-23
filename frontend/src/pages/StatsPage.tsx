import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { useApi } from "../api/useApi";
import type { SankeyData, StatsSummary } from "../types";

function useChart(
  ref: React.RefObject<HTMLDivElement | null>,
  optionFactory: () => echarts.EChartsOption,
  deps: unknown[]
) {
  const chartRef = useRef<echarts.ECharts | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    chartRef.current = chart;

    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ref]);

  useEffect(() => {
    chartRef.current?.setOption(optionFactory());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chartRef.current, ...deps]);
}

const STATUS_COLORS: Record<string, string> = {
  Saved: "#71717a",
  Applied: "#38bdf8",
  "In Progress": "#818cf8",
  OA: "#a78bfa",
  "Tech Interview": "#c084fc",
  Onsite: "#e879f9",
  "Hiring Mgr": "#f472b6",
  Offer: "#34d399",
  Rejected: "#f87171",
  "No Response": "#52525b",
};

export default function StatsPage() {
  const summary = useApi<StatsSummary>("/stats/summary");
  const sankey = useApi<SankeyData>("/stats/sankey");

  const sankeyRef = useRef<HTMLDivElement>(null);
  const weeklyRef = useRef<HTMLDivElement>(null);

  useChart(
    sankeyRef,
    () => ({
      backgroundColor: "transparent",
      tooltip: { trigger: "item", triggerOn: "mousemove" },
      series: [
        {
          type: "sankey",
          layout: "none",
          emphasis: { focus: "adjacency" },
          nodeGap: 14,
          label: { color: "#d4d4d8", fontSize: 12 },
          data: (sankey.data?.nodes ?? []).map((n) => ({
            name: n.name,
            itemStyle: { color: STATUS_COLORS[n.name] ?? "#52525b" },
          })),
          links: sankey.data?.links ?? [],
          lineStyle: { color: "gradient", curveness: 0.55, opacity: 0.35 },
        },
      ],
    }),
    [sankey.data]
  );

  useChart(
    weeklyRef,
    () => ({
      backgroundColor: "transparent",
      grid: { left: 40, right: 16, top: 24, bottom: 28 },
      xAxis: {
        type: "category",
        data: (summary.data?.per_week_last_8 ?? []).map((w) => w.week_start.slice(5)),
        axisLabel: { color: "#71717a" },
      },
      yAxis: {
        type: "value",
        minInterval: 1,
        axisLabel: { color: "#71717a" },
        splitLine: { lineStyle: { color: "#27272a" } },
      },
      series: [
        {
          type: "bar",
          data: (summary.data?.per_week_last_8 ?? []).map((w) => w.count),
          itemStyle: { color: "#34d399", borderRadius: 4 },
        },
      ],
    }),
    [summary.data]
  );

  const s = summary.data;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: "Total applications", value: s?.total_applications ?? "—" },
          { label: "Active", value: s?.active_applications ?? "—" },
          {
            label: "Response rate",
            value: s ? `${Math.round(s.response_rate * 100)}%` : "—",
          },
          { label: "Offers", value: s?.by_status["offer"] ?? 0 },
        ].map((c) => (
          <div
            key={c.label}
            className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4"
          >
            <div className="text-2xl font-semibold">{c.value}</div>
            <div className="text-xs text-zinc-500 mt-1">{c.label}</div>
          </div>
        ))}
      </div>

      <section className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
        <h2 className="text-sm font-medium text-zinc-400 mb-3">Application funnel</h2>
        <div ref={sankeyRef} className="h-[420px] w-full" />
        {sankey.data && sankey.data.links.length === 0 && (
          <p className="text-sm text-zinc-500 text-center -mt-40">
            Add applications and move them through statuses to see your funnel.
          </p>
        )}
      </section>

      <section className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
        <h2 className="text-sm font-medium text-zinc-400 mb-3">Applications per week</h2>
        <div ref={weeklyRef} className="h-[240px] w-full" />
      </section>
    </div>
  );
}
