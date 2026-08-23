import { useState } from "react";
import { get, post } from "../api/client";
import { useApi } from "../api/useApi";
import type { Job, JobPage } from "../types";

const CATEGORY_LABELS: Record<string, string> = {
  fpga: "FPGA",
  design_verification: "Design Verification",
  chip_design: "Chip Design",
  hardware_other: "Hardware",
};

const LEVEL_LABELS: Record<string, string> = {
  intern: "Internship",
  new_grad: "New Grad",
  experienced: "Experienced",
};

function timeAgo(iso: string | null): string {
  if (!iso) return "unknown";
  const diff = Date.now() - new Date(iso).getTime();
  const days = Math.floor(diff / 86400000);
  if (days <= 0) return "today";
  if (days === 1) return "1 day ago";
  if (days < 14) return `${days} days ago`;
  const weeks = Math.floor(days / 7);
  return `${weeks}w ago`;
}

function JobCard({ job, onTrack }: { job: Job; onTrack: (id: number) => void }) {
  const [open, setOpen] = useState(false);
  const posted = timeAgo(job.posted_at ?? job.first_seen_at);
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 hover:border-zinc-700 transition-colors">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            {job.is_prestige && (
              <span className="text-[11px] font-medium px-1.5 py-0.5 rounded bg-amber-400/15 text-amber-300">
                ★ prestige
              </span>
            )}
            <span className="text-[11px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-300">
              {CATEGORY_LABELS[job.category] ?? job.category}
            </span>
            <span className="text-[11px] px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-300">
              {LEVEL_LABELS[job.level] ?? job.level}
            </span>
          </div>
          <h3 className="mt-1.5 font-medium leading-snug">{job.title}</h3>
          <p className="text-sm text-zinc-400 mt-0.5">
            {job.company}
            {job.location ? ` · ${job.location}` : ""} · seen {timeAgo(job.first_seen_at)}
            {job.posted_at ? ` · posted ${posted}` : ""}
          </p>
        </div>
        <div className="flex flex-col items-end gap-2 shrink-0">
          <a
            href={job.url}
            target="_blank"
            rel="noreferrer"
            className="text-sm px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-zinc-950 font-medium"
          >
            Apply →
          </a>
          <button
            onClick={() => onTrack(job.id)}
            className="text-xs px-3 py-1 rounded-lg border border-zinc-700 text-zinc-300 hover:bg-zinc-800"
          >
            + Track
          </button>
        </div>
      </div>
      {job.highlights && job.highlights.length > 0 && (
        <>
          <button
            onClick={() => setOpen(!open)}
            className="mt-2 text-xs text-zinc-500 hover:text-zinc-300"
          >
            {open ? "▾ hide highlights" : "▸ highlights"}
          </button>
          {open && (
            <ul className="mt-1 space-y-1 list-disc list-inside text-sm text-zinc-300">
              {job.highlights.map((h, i) => (
                <li key={i} className="line-clamp-2">
                  {h}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

export default function JobsPage() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [level, setLevel] = useState("intern");
  const [prestigeOnly, setPrestigeOnly] = useState(false);
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(0);

  const params = new URLSearchParams({
    limit: "25",
    offset: String(page * 25),
    sort,
  });
  if (q) params.set("q", q);
  if (category) params.set("category", category);
  if (level) params.set("level", level);
  if (prestigeOnly) params.set("prestige_only", "true");

  const { data, loading, error, reload } = useApi<JobPage>(`/jobs?${params}`, [
    q,
    category,
    level,
    prestigeOnly,
    sort,
    page,
  ]);

  const trackJob = async (jobId: number) => {
    await post(`/jobs/${jobId}/track`);
    alert("Added to your application tracker as 'Saved'");
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / 25)) : 1;

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 mb-6">
        <input
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(0);
          }}
          placeholder="Search company / title…"
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm w-64 focus:outline-none focus:border-emerald-500"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm"
        >
          <option value="">All categories</option>
          {Object.entries(CATEGORY_LABELS).map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
        <select
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm"
        >
          <option value="">All levels</option>
          <option value="intern">Internship</option>
          <option value="new_grad">New Grad</option>
        </select>
        <label className="flex items-center gap-1.5 text-sm text-zinc-400">
          <input
            type="checkbox"
            checked={prestigeOnly}
            onChange={(e) => setPrestigeOnly(e.target.checked)}
            className="accent-amber-400"
          />
          Prestige only ★
        </label>
        <select
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm"
        >
          <option value="newest">Newest first</option>
          <option value="score">Relevance</option>
          <option value="company">Company</option>
        </select>
        <span className="ml-auto text-sm text-zinc-500">
          {data ? `${data.total} jobs` : loading ? "…" : ""}
        </span>
      </div>

      {error && (
        <p className="text-red-400 text-sm mb-4">
          Backend unreachable — is it running? (<code>make api</code>) — {error}
        </p>
      )}

      <div className="space-y-3">
        {data?.items.map((job) => (
          <JobCard key={job.id} job={job} onTrack={trackJob} />
        ))}
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-4 mt-6 text-sm">
          <button
            disabled={page === 0}
            onClick={() => setPage(page - 1)}
            className="px-3 py-1.5 rounded-lg border border-zinc-700 disabled:opacity-30"
          >
            Prev
          </button>
          <span className="text-zinc-500">
            page {page + 1} / {totalPages}
          </span>
          <button
            disabled={page >= totalPages - 1}
            onClick={() => setPage(page + 1)}
            className="px-3 py-1.5 rounded-lg border border-zinc-700 disabled:opacity-30"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
