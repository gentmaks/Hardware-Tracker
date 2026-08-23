import { useEffect, useMemo, useRef, useState } from "react";
import * as echarts from "echarts";
import { post } from "../api/client";
import { useApi } from "../api/useApi";
import type { ConceptGraph, DailyQuestion, PrepQuestion } from "../types";

const CLUSTER_COLORS = [
  "#34d399", "#38bdf8", "#a78bfa", "#f472b6", "#fbbf24",
  "#fb7185", "#4ade80", "#22d3ee", "#e879f9", "#facc15",
];

function clusterColor(cluster: string | null): string {
  const idx =
    Math.abs(
      [...(cluster ?? "General")].reduce((a, c) => a + c.charCodeAt(0), 0)
    ) % CLUSTER_COLORS.length;
  return CLUSTER_COLORS[idx];
}

const CONFIDENCE_LABELS = ["unseen", "shaky", "getting there", "mastered"];

function DailyQuestionCard() {
  const { data, loading, error, reload } = useApi<DailyQuestion>("/prep/questions/daily");

  const [showAnswer, setShowAnswer] = useState(false);
  const [busy, setBusy] = useState(false);

  const review = async (confidence: number) => {
    if (!data) return;
    setBusy(true);
    try {
      await post(`/prep/questions/${data.question.id}/review?confidence=${confidence}`);
      setShowAnswer(false);
      reload();
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <p className="text-sm text-zinc-500">Loading today's question…</p>;
  if (error) return <p className="text-sm text-zinc-500">{error}</p>;

  const q = data!.question;
  return (
    <section className="rounded-xl border border-emerald-800/50 bg-gradient-to-b from-emerald-950/30 to-zinc-900/50 p-5">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-emerald-400 uppercase tracking-wide">
          Daily question · {data!.day} {data!.completed ? "· done ✓" : ""}
        </span>
        <span className="text-xs px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-300">
          {q.cluster ?? "General"}
        </span>
      </div>
      <h2 className="text-lg font-medium">{q.title}</h2>
      {q.question_text && (
        <p className="text-sm text-zinc-400 mt-1 whitespace-pre-wrap">{q.question_text}</p>
      )}
      {!showAnswer && (
        <button
          onClick={() => setShowAnswer(true)}
          className="mt-3 text-sm px-3 py-1.5 rounded-lg border border-emerald-700 text-emerald-300 hover:bg-emerald-900/40"
        >
          Reveal my notes
        </button>
      )}
      {showAnswer && q.answer_notes && (
        <div className="mt-3 rounded-lg bg-zinc-900/80 border border-zinc-800 p-3 text-sm text-zinc-300 whitespace-pre-wrap max-h-64 overflow-auto">
          {q.answer_notes}
        </div>
      )}
      <div className="mt-4 flex items-center gap-2 flex-wrap">
        <span className="text-xs text-zinc-500 mr-1">How solid are you?</span>
        {[0, 1, 2, 3].map((c) => (
          <button
            key={c}
            disabled={busy}
            onClick={() => review(c)}
            className={`text-xs px-2.5 py-1 rounded-lg border transition-colors ${
              q.confidence === c
                ? "border-emerald-500 bg-emerald-500/15 text-emerald-300"
                : "border-zinc-700 text-zinc-400 hover:bg-zinc-800"
            }`}
          >
            {CONFIDENCE_LABELS[c]}
          </button>
        ))}
      </div>
    </section>
  );
}

function ConceptMap() {
  const { data } = useApi<ConceptGraph>("/prep/concepts/graph");
  const ref = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<string | null>(null);

  const option = useMemo(() => {
    if (!data) return {};
    const nodes = data.nodes.map((n) => {
      const isConcept = n.kind === "concept";
      const color = isConcept
        ? clusterColor(n.cluster)
        : n.confidence === 3
          ? "#059669"
          : n.confidence === 0
            ? "#3f3f46"
            : "#0ea5e9";
      return {
        id: n.id,
        name: n.name,
        symbolSize: isConcept ? 14 + 3 * (n.question_count ?? 0) : 8 + 3 * (n.confidence ?? 0),
        itemStyle: { color, borderColor: "#18181b" },
        label: {
          show: isConcept || (n.confidence ?? 0) < 2,
          fontSize: isConcept ? 12 : 10,
          color: "#d4d4d8",
        },
        category: n.cluster,
      };
    });
    return {
      backgroundColor: "transparent",
      tooltip: {
        formatter: (p: { data: { name?: string } }) =>
          (p.data as { name?: string }).name?.slice(0, 90) ?? "",
      },
      series: [
        {
          type: "graph",
          layout: "force",
          roam: true,
          draggable: true,
          force: { repulsion: 120, edgeLength: 60, gravity: 0.08 },
          data: nodes,
          links: data.links,
          lineStyle: { color: "#27272a", curveness: 0 },
          emphasis: { focus: "adjacency", lineStyle: { color: "#34d399" } },
        },
      ],
    };
  }, [data]);

  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    chart.on("click", (params) => {
      const d = params.data as { id?: string } | null;
      setSelected(String(d?.id ?? params.name));
    });
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
  }, []);

  useEffect(() => {
    if (!ref.current) return;
    echarts.getInstanceByDom(ref.current)?.setOption(option);
  }, [option]);

  return (
    <div>
      <div ref={ref} className="h-[480px] w-full rounded-xl border border-zinc-800 bg-zinc-900/50" />
      {selected && <QuestionDetail nodeId={selected} />}
    </div>
  );
}

function QuestionDetail({ nodeId }: { nodeId: string }) {
  const id = nodeId.startsWith("q") ? Number(nodeId.slice(1)) : null;
  const { data } = useApi<PrepQuestion[]>(id ? `/prep/questions?limit=1000` : null);
  const question = data?.find((x) => x.id === id);
  if (!question) return null;

  const review = async (confidence: number) => {
    await post(`/prep/questions/${question.id}/review?confidence=${confidence}`);
    location.reload();
  };

  return (
    <div className="mt-3 rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
      <div className="flex items-center justify-between">
        <h3 className="font-medium">{question.title}</h3>
        <span className="text-xs text-zinc-500">{question.difficulty}</span>
      </div>
      {(question.concepts ?? []).length > 0 && (
        <p className="text-xs text-zinc-500 mt-1">{(question.concepts ?? []).join(" · ")}</p>
      )}
      {question.answer_notes && (
        <p className="text-sm text-zinc-300 mt-2 whitespace-pre-wrap max-h-40 overflow-auto">
          {question.answer_notes}
        </p>
      )}
      <div className="mt-3 flex gap-2">
        {[1, 2, 3].map((c) => (
          <button
            key={c}
            onClick={() => review(c)}
            className="text-xs px-2.5 py-1 rounded-lg border border-zinc-700 hover:bg-zinc-800"
          >
            mark {CONFIDENCE_LABELS[c]}
          </button>
        ))}
      </div>
    </div>
  );
}

function QuestionBank() {
  const [cluster, setCluster] = useState("");
  const clusters = useApi<{ cluster: string; question_count: number }[]>("/prep/clusters");
  const { data, loading } = useApi<PrepQuestion[]>(
    `/prep/questions${cluster ? `?cluster=${encodeURIComponent(cluster)}` : ""}`,
    [cluster]
  );

  return (
    <section>
      <div className="flex items-center gap-2 mb-3 flex-wrap">
        <h2 className="text-sm font-medium text-zinc-400 mr-2">Question bank</h2>
        <button
          onClick={() => setCluster("")}
          className={`text-xs px-2.5 py-1 rounded-lg border ${
            cluster === "" ? "border-emerald-500 text-emerald-300" : "border-zinc-700 text-zinc-400"
          }`}
        >
          All
        </button>
        {(clusters.data ?? []).map((c) => (
          <button
            key={c.cluster}
            onClick={() => setCluster(c.cluster)}
            className={`text-xs px-2.5 py-1 rounded-lg border ${
              cluster === c.cluster
                ? "border-emerald-500 text-emerald-300"
                : "border-zinc-700 text-zinc-400 hover:bg-zinc-800"
            }`}
          >
            {c.cluster} ({c.question_count})
          </button>
        ))}
      </div>
      {loading && <p className="text-sm text-zinc-500">Loading…</p>}
      <ul className="grid md:grid-cols-2 gap-2">
        {(data ?? []).slice(0, 100).map((q) => (
          <li
            key={q.id}
            className="rounded-lg border border-zinc-800 bg-zinc-900/40 px-3 py-2 text-sm flex items-start justify-between gap-2"
          >
            <span>{q.title}</span>
            <span
              className={`text-[11px] shrink-0 px-1.5 py-0.5 rounded ${
                q.confidence >= 2
                  ? "bg-emerald-500/15 text-emerald-300"
                  : q.confidence === 1
                    ? "bg-sky-500/15 text-sky-300"
                    : "bg-zinc-700/40 text-zinc-500"
              }`}
              title={CONFIDENCE_LABELS[q.confidence]}
            >
              {CONFIDENCE_LABELS[q.confidence]}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function PrepPage() {
  return (
    <div className="space-y-6">
      <DailyQuestionCard />
      <section>
        <h2 className="text-sm font-medium text-zinc-400 mb-3">Concept map</h2>
        <ConceptMap />
      </section>
      <QuestionBank />
    </div>
  );
}
