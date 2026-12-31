import { useState } from "react";
import type { Workspace } from "../hooks/workspace";

export function FindingReview({
  w,
  open,
}: {
  w: Workspace;
  open: (kind: string) => void;
}) {
  const row = w.row!,
    d = row.data;
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [outcomes, setOutcomes] = useState<Record<string, string>>({});
  return (
    <>
      {Object.entries(d.dispositions ?? {}).map(([name, item]) => (
        <p key={name}>
          <strong>
            {name} · {item.outcome.replaceAll("_", " ")}
          </strong>
          <br />
          {item.reason}
        </p>
      ))}
      {Object.entries(d.finding_options ?? {}).map(([name, option]) => {
        const prior = d.dispositions?.[name];
        if (prior && prior.outcome !== "open_escalation") return null;
        const allowed = option.outcomes.filter(
          (value) => value !== prior?.outcome,
        );
        if (!allowed.length) return null;
        return (
          <details key={name} className="action">
            <summary>Review {name} finding</summary>
            <p>Check each cited fact before saving your decision.</p>
            {option.sources.map((ref) => (
              <button
                key={ref.id}
                className="line"
                onClick={() => open(ref.document)}
              >
                {ref.document} · {ref.field} · v{ref.version} · p. {ref.page}
              </button>
            ))}
            <label>
              {name} outcome
              <select
                value={outcomes[name] ?? ""}
                onChange={(e) =>
                  setOutcomes({ ...outcomes, [name]: e.target.value })
                }
              >
                <option value="">Select outcome</option>
                {allowed.map((outcome) => (
                  <option key={outcome} value={outcome}>
                    {outcome.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {name} evidence rationale
              <textarea
                value={notes[name] ?? ""}
                maxLength={500}
                onChange={(e) => setNotes({ ...notes, [name]: e.target.value })}
              />
            </label>
            <button
              className="primary"
              disabled={
                w.working ||
                !outcomes[name] ||
                (notes[name] ?? "").trim().length < 5
              }
              onClick={() =>
                w.send("findings/" + name + "/dispositions", {
                  case: row.id,
                  snapshot: d.snapshot,
                  outcome: outcomes[name],
                  facts: option.facts,
                  reason: notes[name],
                })
              }
            >
              Save {name} decision
            </button>
          </details>
        );
      })}
    </>
  );
}
