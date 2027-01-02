import { useEffect, useState } from "react";
import { Clock3, FileSearch, Activity } from "lucide-react";
import type { Workspace } from "../hooks/workspace";
import { titles, money } from "../components/ui";
import { download } from "../services/api";

type Source = {
  document: string;
  document_id: string;
  field: string;
  value: string | null;
  version: number;
  page: number;
  origin: string;
  fact_revision: number;
};
type Entry = {
  issue: string;
  version: number;
  at: number | null;
  current: boolean;
  state: string;
  previous: Source[] | null;
  sources: Source[];
  cause: string;
  uncertainty: string;
  owner: string;
  waits: { reason: string; owner: string; due: number; status: string }[];
};
type History = {
  version: number;
  review: string | null;
  verified: string;
  history: Entry[];
};
type Metrics = {
  mode: string;
  revision: string | null;
  queue: number;
  oldest: number;
  failed: number;
  waiting: number;
  recovered: number;
  verified: number;
  unresolved: number;
  reserved: number;
  limit: number;
  pages: number | null;
  tokens: number | null;
};
const date = (time: number) =>
  new Date(time * 1000).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }) + " IST";
function value(s: Source) {
  if (s.value == null) return "Unreadable";
  if (["fee", "principal", "premium", "credit"].includes(s.field))
    return money(s.value);
  return s.field === "rate" ? s.value + "%" : s.value;
}
function useRead<T>(w: Workspace, path: string, version: number) {
  const [data, setData] = useState<T>(),
    [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setData(undefined);
    setError("");
    w.request(path)
      .then((r) => r.json())
      .then((d) => {
        if (active) setData(d);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [w.request, path, version]);
  return { data, error };
}
export function Timeline({
  w,
  open,
}: {
  w: Workspace;
  open: (k: string) => void;
}) {
  const { data, error } = useRead<History>(
    w,
    "cases/" + w.id + "/timeline",
    w.row!.version,
  );
  const [filter, setFilter] = useState("");
  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p role="status">Loading evidence history…</p>;
  return (
    <section aria-label="Finding timeline" className="insights">
      <header>
        <h2>Finding timeline</h2>
        <select
          aria-label="Filter findings"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="">All findings</option>
          {[...new Set(data.history.map((h) => h.issue))].map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </header>
      <div className="metrics">
        <div>
          <small>Remaining review exposure</small>
          <strong>{money(data.review)}</strong>
        </div>
        <div>
          <small>Verified credits</small>
          <strong>{money(data.verified)}</strong>
        </div>
      </div>
      {!data.history.length && <p>No recorded discrepancies.</p>}
      {data.history
        .filter((h) => !filter || h.issue === filter)
        .map((h) => (
          <article className="revision" key={h.issue + h.version}>
            <small>
              {h.current ? "Current evidence" : "Earlier evidence"} · v
              {h.version} {h.at && " · " + date(h.at)}
            </small>
            <h3 className="capitalize">
              {h.issue} · {h.state.replaceAll("_", " ")}
            </h3>
            <p>{h.cause}</p>
            {h.sources.map((s) => {
              const prev = h.previous?.find(
                (p) => p.document === s.document && p.field === s.field,
              );
              const latest = w.row!.data.docs[s.document]?.id === s.document_id;
              return (
                <button
                  key={s.document + s.field}
                  className="sourceLine"
                  onClick={async () => {
                    if (latest) {
                      open(s.document);
                      return;
                    }
                    try {
                      const r = await w.request(
                        "documents/" + s.document_id + "/file",
                      );
                      await download(r, s.document + "-v" + s.version);
                    } catch (e) {
                      w.fail((e as Error).message);
                    }
                  }}
                >
                  <span>
                    <FileSearch size={15} /> {titles[s.document]} · {s.field}
                    <small>
                      {latest ? "View" : "Download archived"} · v{s.version} ·
                      p. {s.page} · {s.origin} · fact {s.fact_revision}
                    </small>
                  </span>
                  <b>
                    {prev && (
                      <>
                        <span className="sr-only">Previous value </span>
                        {value(prev)} →{" "}
                      </>
                    )}
                    <span className="sr-only">Recorded value </span>
                    {value(s)}
                  </b>
                </button>
              );
            })}
            <p>{h.uncertainty}</p>
            {h.waits.length ? (
              h.waits.map((r, i) => (
                <p key={i}>
                  <Clock3 size={14} /> {r.reason.replaceAll("_", " ")} ·{" "}
                  {r.owner} ·{" "}
                  {r.status === "escalated" ? "Overdue since" : "Due"}{" "}
                  {date(r.due)}
                </p>
              ))
            ) : (
              <small>Owner · {h.owner} · No active evidence deadline</small>
            )}
          </article>
        ))}
    </section>
  );
}

export function Operations({ w }: { w: Workspace }) {
  const [refresh, setRefresh] = useState(0);
  const { data: d, error } = useRead<Metrics>(w, "operations", refresh);
  return (
    <section className="insights" aria-label="Operations">
      <header>
        <h2>
          <Activity size={18} /> Operations
        </h2>
        <button className="secondary" onClick={() => setRefresh((x) => x + 1)}>
          Refresh metrics
        </button>
      </header>
      {error ? (
        <p role="alert">{error}</p>
      ) : !d ? (
        <p role="status">Loading operations…</p>
      ) : (
        <>
          <small>
            Assigned cases · {d.mode} · Build{" "}
            {d.revision?.slice(0, 12) ?? "unreported"}
          </small>
          <div className="metrics">
            {[
              ["Queued or leased", d.queue],
              ["Oldest work", d.oldest + "s"],
              ["Failed jobs to date", d.failed],
              ["Cases awaiting evidence", d.waiting],
              ["Completed recovery jobs", d.recovered],
              ["Verified actions", d.verified],
              ["Unresolved operations", d.unresolved],
              ["Tenant attempts today (UTC)", d.reserved + " / " + d.limit],
              ["Reported document pages", d.pages],
              ["Latest investigation tokens", d.tokens],
            ].map(([label, n]) => (
              <div key={label}>
                <small>{label}</small>
                <strong>{n ?? "Unavailable"}</strong>
              </div>
            ))}
          </div>
          <p>
            Reservations count attempts. Provider billing is unavailable.
            Recovery jobs require separate outcome verification.
          </p>
        </>
      )}
    </section>
  );
}
