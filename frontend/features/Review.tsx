import { useState } from "react";
import { FindingReview } from "./FindingReview";
import type { Workspace } from "../hooks/workspace";
import { Badge, money, titles } from "../components/ui";
export function Review({
  w,
  open,
}: {
  w: Workspace;
  open: (kind: string) => void;
}) {
  const row = w.row!,
    d = row.data,
    r = d.result;
  const [reason, setReason] = useState(""),
    [fault, setFault] = useState("normal"),
    [amount, setAmount] = useState(d.remaining_fee ?? "");
  const path = "cases/" + row.id;
  const last = d.actions.at(-1);
  const canClose = d.can_close;
  const validAmount =
    /^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/.test(amount) &&
    Number(amount) > 0 &&
    Number(amount) <= Number(d.remaining_fee);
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
          {x.payload.allocations?.fee && (
            <p>Processing fee · {money(x.payload.allocations.fee)}</p>
          )}
          {x.status === "pending" && x.payload.expires && (
            <small>
              Expires {new Date(x.payload.expires * 1000).toISOString()}
            </small>
          )}
          {w.role === "reviewer" && x.status === "pending" && r && (
            <div className="insights">
              <h3>Decision summary</h3>
              <p>
                {x.payload.kind === "adjustment"
                  ? "Only the supported fee allocation can be credited. This approval leaves other findings open."
                  : "This task assigns staff review and moves no funds."}
              </p>
              {r.links
                ?.filter((link) =>
                  x.payload.kind === "adjustment"
                    ? link.name === "fee"
                    : r.findings.includes(link.name),
                )
                .flatMap(
                  (link) =>
                    link.locators?.map((ref) => (
                      <button
                        className="sourceLine"
                        key={link.name + ref.document + ref.field}
                        onClick={() => open(ref.document)}
                      >
                        {titles[ref.document]} · {ref.field} · v{ref.version} ·
                        p. {ref.page}
                      </button>
                    )) ?? [],
                )}
              <b>Alternatives</b>
              {r.findings.includes("insurance") && (
                <p>
                  Premium credit excluded. A deduction alone cannot establish
                  authorization or refund eligibility.
                </p>
              )}
              {r.findings.includes("residual") && (
                <p>
                  The unexplained balance needs a receipt before any correction.
                </p>
              )}
              {d.plan?.override && <p>{d.plan.override}</p>}
              <p>
                Reject if the sources disagree with this proposal, or request
                evidence if a record is missing.
              </p>
            </div>
          )}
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
            {d.available_actions.includes("adjustment") && (
              <label>
                Fee allocation (INR)
                <input
                  inputMode="decimal"
                  maxLength={15}
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  aria-invalid={!validAmount}
                />
                <small>Remaining fee · {money(d.remaining_fee)}</small>
              </label>
            )}
            <div className="flex gap-2 flex-wrap">
              {d.available_actions.includes("adjustment") && (
                <button
                  className="primary"
                  disabled={w.working || !validAmount}
                  onClick={() =>
                    w.send(path + "/proposals", {
                      kind: "adjustment",
                      fault,
                      currency: "INR",
                      allocations: { fee: amount },
                    })
                  }
                >
                  Propose {money(validAmount ? amount : null)} credit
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
      <FindingReview w={w} open={open} />
      {w.role === "reviewer" && (last?.status === "pending" || canClose) && (
        <>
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
              disabled={w.working || reason.trim().length < 5}
              onClick={() => w.send(path + "/closure", { reason })}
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
