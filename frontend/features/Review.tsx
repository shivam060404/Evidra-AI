import { useState } from "react";
import type { Workspace } from "../hooks/workspace";
import { Badge, money } from "../components/ui";
export function Review({ w }: { w: Workspace }) {
  const row = w.row!,
    d = row.data,
    r = d.result;
  const [reason, setReason] = useState(""),
    [fault, setFault] = useState("normal"),
    [dispositions, setDispositions] = useState<Record<string, string>>({});
  const path = "cases/" + row.id;
  const last = d.actions.at(-1);
  const canClose =
    row.status === "Verified" ||
    (row.status === "Review" && r?.findings.length === 0);
  return (
    <section>
      <h3>Sandbox review</h3>
      <p>
        Simulated ledger only. Missing evidence does not establish misconduct or
        entitlement to a refund.
      </p>
      {d.change && <p>Evidence changed · {d.change}</p>}
      {d.actions.map((x) => (
        <div className="action" key={x.id}>
          <header>
            <b>
              {x.payload.kind === "adjustment"
                ? "Credit " + money(x.payload.amount)
                : "Assign review task"}
            </b>
            <Badge text={x.status} />
          </header>
          <p>
            Expected{" "}
            {x.payload.kind === "adjustment"
              ? money(x.payload.expected) + " cumulative receipts"
              : "reviewer assignment"}{" "}
            · {x.payload.fault} · v{x.payload.version}
          </p>
          <small>
            Snapshot {x.payload.snapshot} · Operation {x.payload.key}
          </small>
          {x.decision && <p>{x.decision.reason}</p>}
          {x.manual_review && w.role === "reviewer" && !x.recovery_pending && (
            <label>
              Reconciliation reason
              <input
                value={reason}
                maxLength={500}
                onChange={(e) => setReason(e.target.value)}
              />
              <button
                className="secondary"
                disabled={w.working || reason.trim().length < 5}
                onClick={() =>
                  w.send(path + "/actions/" + x.id + "/reconciliation", {
                    reason,
                  })
                }
              >
                Request independent read-back
              </button>
            </label>
          )}
          {x.verification && (
            <>
              <b>
                {x.verification.ok
                  ? "Read-back verified"
                  : "Verification exception"}
              </b>
              {x.verification.entries?.map((e) => (
                <div key={e.id} className="line">
                  <small>{e.id}</small>
                  {money(e.amount)}
                </div>
              ))}
              <p>Read-back total {money(x.verification.total)}</p>
            </>
          )}
        </div>
      ))}
      {w.role === "analyst" &&
        r &&
        row.status === "Review" &&
        !!r.findings.length &&
        !!d.available_actions?.length && (
          <>
            <label>
              Sandbox behaviour{" "}
              <select value={fault} onChange={(e) => setFault(e.target.value)}>
                {["normal", "timeout", "delayed", "incorrect", "rejected"].map(
                  (f) => (
                    <option key={f}>{f}</option>
                  ),
                )}
              </select>
            </label>
            <div className="flex gap-2 flex-wrap">
              {d.available_actions.includes("adjustment") && (
                <button
                  className="primary"
                  disabled={w.working}
                  onClick={() =>
                    w.send(path + "/actions", { kind: "adjustment", fault })
                  }
                >
                  Propose {money(r.review)} credit
                </button>
              )}
              {d.available_actions.includes("review_task") && (
                <button
                  disabled={w.working}
                  className="secondary"
                  onClick={() =>
                    w.send(path + "/actions", { kind: "review_task", fault })
                  }
                >
                  Propose review task
                </button>
              )}
            </div>
          </>
        )}
      {w.role === "reviewer" && (last?.status === "pending" || canClose) && (
        <>
          {canClose &&
            r?.findings.map((k) => (
              <label key={k}>
                {k} disposition
                <input
                  value={dispositions[k] || ""}
                  onChange={(e) =>
                    setDispositions({ ...dispositions, [k]: e.target.value })
                  }
                />
              </label>
            ))}
          <textarea
            value={reason}
            aria-label="Reviewer reason"
            maxLength={500}
            placeholder="Reviewer reason"
            onChange={(e) => setReason(e.target.value)}
          />
          {canClose ? (
            <button
              className="primary"
              disabled={
                w.working ||
                reason.trim().length < 5 ||
                r?.findings.some(
                  (k) => (dispositions[k] || "").trim().length < 5,
                )
              }
              onClick={() =>
                w.send(path + "/closure", { reason, dispositions })
              }
            >
              Record disposition and close
            </button>
          ) : (
            <div className="flex gap-2 flex-wrap">
              {["approve", "reject", "request"].map((decision) => (
                <button
                  disabled={reason.trim().length < 5 || w.working}
                  className={decision === "approve" ? "primary" : "secondary"}
                  key={decision}
                  onClick={() =>
                    w.send("approvals/" + last!.id + "/decisions", {
                      case: row.id,
                      decision,
                      digest: last!.digest,
                      reason,
                    })
                  }
                >
                  {decision === "request" ? "Request evidence" : decision}
                </button>
              ))}
            </div>
          )}
        </>
      )}
      {d.closure && <p>Closed · {d.closure.reason}</p>}
    </section>
  );
}
