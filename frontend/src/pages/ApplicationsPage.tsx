import { useState } from "react";
import { del, patch, post } from "../api/client";
import { useApi } from "../api/useApi";
import {
  STATUS_LABELS,
  STATUS_ORDER,
  type Application,
  type Status,
} from "../types";

const STATUS_STYLES: Record<Status, string> = {
  saved: "bg-zinc-500/15 text-zinc-300",
  applied: "bg-sky-500/15 text-sky-300",
  in_progress: "bg-indigo-500/15 text-indigo-300",
  oa: "bg-violet-500/15 text-violet-300",
  technical_interview: "bg-purple-500/15 text-purple-300",
  onsite: "bg-fuchsia-500/15 text-fuchsia-300",
  hiring_manager: "bg-pink-500/15 text-pink-300",
  offer: "bg-emerald-500/20 text-emerald-300 font-semibold",
  rejected: "bg-red-500/15 text-red-400",
};

function AddApplicationForm({ onAdded }: { onAdded: () => void }) {
  const [company, setCompany] = useState("");
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!company || !title) return;
    setBusy(true);
    try {
      await post("/applications", {
        company,
        title,
        url: url || null,
        status: "applied",
      });
      setCompany("");
      setTitle("");
      setUrl("");
      onAdded();
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      onSubmit={submit}
      className="flex flex-wrap gap-2 items-center rounded-xl border border-zinc-800 bg-zinc-900/50 p-3"
    >
      <input
        value={company}
        onChange={(e) => setCompany(e.target.value)}
        placeholder="Company"
        className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-800 text-sm w-40"
      />
      <input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        placeholder="Role title"
        className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-800 text-sm w-64"
      />
      <input
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        placeholder="Posting URL (optional)"
        className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-800 text-sm w-72"
      />
      <button
        type="submit"
        disabled={busy || !company || !title}
        className="text-sm px-4 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-zinc-950 font-medium"
      >
        + Logged as applied
      </button>
    </form>
  );
}

function ApplicationRow({
  app,
  onChanged,
}: {
  app: Application;
  onChanged: () => void;
}) {
  const changeStatus = async (status: Status) => {
    await patch(`/applications/${app.id}`, { status });
    onChanged();
  };

  const remove = async () => {
    if (!confirm(`Delete application to ${app.company}?`)) return;
    await del(`/applications/${app.id}`);
    onChanged();
  };

  const lastEvent = app.history[app.history.length - 1];

  return (
    <tr className="border-b border-zinc-800/60 hover:bg-zinc-900/40">
      <td className="py-2.5 pr-3">
        <div className="font-medium">{app.company}</div>
        <div className="text-xs text-zinc-500">{app.title}</div>
      </td>
      <td className="py-2.5 pr-3">
        <span className={`text-xs px-2 py-1 rounded-md ${STATUS_STYLES[app.status]}`}>
          {STATUS_LABELS[app.status]}
        </span>
      </td>
      <td className="py-2.5 pr-3 text-xs text-zinc-500">
        {lastEvent ? new Date(lastEvent.occurred_at).toLocaleDateString() : "—"}
      </td>
      <td className="py-2.5 pr-3">
        <select
          value={app.status}
          onChange={(e) => changeStatus(e.target.value as Status)}
          className="px-2 py-1 rounded-lg bg-zinc-900 border border-zinc-800 text-xs"
        >
          {STATUS_ORDER.map((s) => (
            <option key={s} value={s}>
              → {STATUS_LABELS[s]}
            </option>
          ))}
        </select>
      </td>
      <td className="py-2.5 pr-3 text-right">
        {app.url && (
          <a
            href={app.url}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-emerald-400 hover:text-emerald-300 mr-3"
          >
            posting
          </a>
        )}
        <button onClick={remove} className="text-xs text-zinc-600 hover:text-red-400">
          delete
        </button>
      </td>
    </tr>
  );
}

export default function ApplicationsPage() {
  const { data, loading, error, reload } = useApi<Application[]>("/applications");

  const grouped = STATUS_ORDER.map((status) => ({
    status,
    apps: data?.filter((a) => a.status === status) ?? [],
  })).filter((g) => g.apps.length > 0);

  return (
    <div className="space-y-6">
      <AddApplicationForm onAdded={reload} />

      {error && <p className="text-red-400 text-sm">{error}</p>}
      {loading && !data && <p className="text-zinc-500 text-sm">Loading…</p>}

      {data && data.length === 0 && (
        <p className="text-zinc-500 text-sm">
          No applications yet — track a job from the Jobs tab or add one above.
        </p>
      )}

      {grouped.map(({ status, apps }) => (
        <section key={status}>
          <h2 className="text-sm font-medium text-zinc-400 mb-2 flex items-center gap-2">
            <span className={`text-xs px-2 py-0.5 rounded-md ${STATUS_STYLES[status]}`}>
              {STATUS_LABELS[status]}
            </span>
            <span className="text-zinc-600">{apps.length}</span>
          </h2>
          <table className="w-full text-sm">
            <tbody>
              {apps.map((a) => (
                <ApplicationRow key={a.id} app={a} onChanged={reload} />
              ))}
            </tbody>
          </table>
        </section>
      ))}
    </div>
  );
}
