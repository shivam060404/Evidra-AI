import { Timeline } from "./Insights";
import { Comparison } from "./Comparison";
import { useState } from "react";
import { ArrowLeft, Download, ArrowUpRight, Play } from "lucide-react";
import { Badge, money, titles } from "../components/ui";
import type { Workspace } from "../hooks/workspace";
import { download } from "../services/api";
import { Conversation } from "./Conversation";
import { Evidence } from "./Evidence";
import { Review } from "./Review";
function focusCaseHeading(node: HTMLHeadingElement | null) {
  node?.focus();
}
export function Investigation({ w }: { w: Workspace }) {
  const row = w.row!,
    d = row.data,
    r = d.result,
    borrower = w.role === "borrower";
  const [tab, setTab] = useState("Overview"),
    [kind, setKind] = useState("kfs");
  const path = "cases/" + row.id;
  const docs = Object.entries(d.docs || {}),
    failed = docs.filter(([, v]) => v.status === "failed").length,
    retryable = docs.filter(
      ([, v]) => v.status === "failed" && v.retryable !== false,
    ).length,
    done = docs.filter(
      ([, v]) => v.status === "ready" || v.status === "review",
    ).length;
  const adjustment = d.actions?.find(
    (x) => x.status === "verified" && x.payload.kind === "adjustment",
  );
  const open = (k: string) => {
    setKind(k);
    setTab("Evidence");
  };
  const operation = d.actions?.at(-1)?.status;
  const next =
    operation === "exception"
      ? "Manual reconciliation required"
      : row.status === "Reconciling"
        ? "Verifying the sandbox operation"
        : row.status === "Executing" || operation === "approved"
          ? "Processing approved operation"
          : failed
            ? "Review failed sources"
            : d.failed_investigation
              ? "Retry the interrupted investigation"
              : !docs.length && w.mode === "live"
                ? "Start live extraction · provider charges apply"
                : docs.length > 0 && done < 6
                  ? "Processing source documents"
                  : d.busy
                    ? "Investigating evidence"
                    : row.status === "Closed"
                      ? "Investigation closed"
                      : row.status === "Verified"
                        ? "Record disposition"
                        : d.actions?.at(-1)?.status === "pending"
                          ? "Review proposal"
                          : d.question
                            ? "Confirm borrower response"
                            : row.status === "Review"
                              ? "Review findings"
                              : "Prepare investigation";
  return (
    <>
      <button className="link" onClick={w.clear}>
        <ArrowLeft size={15} /> All cases
      </button>
      <header>
        <div>
          <h1 tabIndex={-1} ref={focusCaseHeading}>
            {d.loan}
          </h1>
          <div className="flex gap-3 items-center flex-wrap">
            <Badge text={row.status} />
            <small>
              Owner · {d.owner} &nbsp; / &nbsp; v{row.version}
            </small>
          </div>
        </div>
        {(d.snapshot || (borrower && d.explanation)) && (
          <button
            className="secondary"
            onClick={async () => {
              try {
                await download(
                  await w.request(path + "/report?version=" + row.version),
                  d.loan + ".html",
                );
              } catch (e) {
                w.fail((e as Error).message);
              }
            }}
          >
            <Download size={16} /> Report
          </button>
        )}
      </header>
      {borrower ? (
        <Conversation w={w} />
      ) : (
        <>
          <div className="tabs">
            {[
              "Overview",
              "Evidence",
              "Conversation",
              "Timeline",
              "Activity",
            ].map((t) => (
              <button
                key={t}
                aria-pressed={tab === t}
                className={tab === t ? "active" : ""}
                onClick={() => setTab(t)}
              >
                {t}
              </button>
            ))}
          </div>
          {d.error && <p role="alert">{d.error}</p>}
          {tab === "Overview" && (
            <>
              <div className="banner">
                <div>
                  <small>Next step</small>
                  <b role="status" aria-live="polite" aria-atomic="true">
                    {next}
                  </b>
                </div>
                {retryable > 0 && w.role === "analyst" && (
                  <button
                    className="primary"
                    disabled={w.working}
                    onClick={() => w.send(path + "/documents/retry")}
                  >
                    Retry failed sources ({retryable})
                  </button>
                )}
                {d.failed_investigation && w.role === "analyst" && (
                  <button
                    className="primary"
                    disabled={w.working}
                    onClick={() => w.send(path + "/investigations")}
                  >
                    Retry investigation
                  </button>
                )}
                {!d.failed_investigation &&
                  !failed &&
                  !r &&
                  w.role === "analyst" && (
                    <button
                      className="primary"
                      disabled={
                        w.working || !!d.busy || !!(docs.length && done < 6)
                      }
                      onClick={() =>
                        w.send(
                          path +
                            (docs.length ? "/investigations" : "/documents"),
                        )
                      }
                    >
                      <Play size={15} />
                      {!docs.length
                        ? w.mode === "live"
                          ? "Extract 6 pages with Sarvam"
                          : "Load sources"
                        : done < 6
                          ? "Extracting " + done + "/6"
                          : d.busy
                            ? "Running…"
                            : "Run investigation"}
                    </button>
                  )}
                {!w.restricted && d.question && !d.busy && (
                  <button
                    className="secondary"
                    onClick={() => w.setRole("borrower")}
                  >
                    Open as borrower
                  </button>
                )}
                {!w.restricted &&
                  d.owner === "reviewer" &&
                  w.role !== "reviewer" && (
                    <button
                      className="secondary"
                      onClick={() => w.setRole("reviewer")}
                    >
                      Open as reviewer
                    </button>
                  )}
              </div>
              {docs.length > 0 && done < 6 && (
                <section aria-live="polite">
                  <h3>Document extraction</h3>
                  <progress
                    className="w-full accent-teal-700"
                    max={6}
                    value={done}
                    aria-label="Processed documents"
                  />
                  <p>
                    {done} of 6 checked ·{" "}
                    {docs.filter(([, v]) => v.status === "processing").length}{" "}
                    processing ·{" "}
                    {docs.filter(([, v]) => v.status === "validating").length}{" "}
                    validating · {failed} failed
                  </p>
                </section>
              )}
              {r && (
                <div className="stats">
                  {[
                    ["Original credit", r.credit],
                    ["Deductions", r.deductions],
                    ["Flagged at intake", r.review],
                    ["Verified credit adjustment", d.verified_credit || "0"],
                  ].map(([label, n]) => (
                    <div key={label}>
                      <small>{label}</small>
                      <strong>{money(n)}</strong>
                    </div>
                  ))}
                </div>
              )}
              {r && <Comparison docs={d.docs} open={open} />}
              <div className="gridMain">
                <div>
                  {r && (
                    <section>
                      <h3>Disbursement breakdown</h3>
                      {r.reason ? (
                        <p>{r.reason}</p>
                      ) : (
                        <>
                          <div className="bar">
                            {[r.credit, r.fee, r.premium].map((n, i) => (
                              <i
                                key={i}
                                style={{
                                  width:
                                    (100 * Number(n)) / Number(r.principal) +
                                    "%",
                                }}
                              />
                            ))}
                          </div>
                          {[
                            ["Principal", r.principal, "sanction"],
                            ["Processing fee", r.fee, "statement"],
                            ["Insurance", r.premium, "insurance"],
                            ["Net credit", r.credit, "statement"],
                            ["Arithmetic residual", r.residual, "statement"],
                          ].map(([name, n, k]) => (
                            <button
                              className="line"
                              key={name}
                              onClick={() => open(k)}
                            >
                              <span>{name}</span>
                              <b>{money(n)} ↗</b>
                            </button>
                          ))}
                          <p>
                            Expected net from KFS · {money(r.expected)}. The
                            review amount is part of the deductions.
                          </p>
                        </>
                      )}
                    </section>
                  )}
                  <section>
                    <h3>
                      Source documents <small>{done} / 6 processed</small>
                    </h3>
                    {[
                      "kfs",
                      "agreement",
                      "statement",
                      "sanction",
                      "insurance",
                      "schedule",
                    ].map((k) => {
                      const doc = d.docs[k];
                      return (
                        doc && (
                          <button
                            key={k}
                            className="line"
                            onClick={() => open(k)}
                          >
                            <span>
                              {titles[k]}
                              <small>Page 1 · {doc.status}</small>
                            </span>
                            <b>
                              {doc.fields?.fee &&
                                "Fee " + money(doc.fields.fee.value)}{" "}
                              <ArrowUpRight size={15} />
                            </b>
                          </button>
                        )
                      );
                    })}
                  </section>
                </div>
                <div>
                  {r && (
                    <section>
                      <h3>Evidence review</h3>
                      <small>
                        Demo rule summaries · independent review pending
                      </small>
                      <p>
                        {r.findings.length
                          ? "Check " + r.findings.join(", ")
                          : "No arithmetic or term discrepancy found."}
                      </p>
                      {r.disclosure && (
                        <p>KFS premium disclosure · {r.disclosure.state}</p>
                      )}
                      {r.authorization && r.findings.includes("insurance") && (
                        <p>Insurance authorization · {r.authorization}</p>
                      )}
                      {adjustment && r.findings.includes("insurance") && (
                        <p>Fee credit verified. Insurance remains open.</p>
                      )}
                      {r.checks && (
                        <details>
                          <summary>Reconciliation checks</summary>
                          {Object.entries(r.checks).map(([key, state]) => (
                            <div className="line" key={key}>
                              <span>{key}</span>
                              <b>{state}</b>
                            </div>
                          ))}
                        </details>
                      )}
                      {d.plan?.mode === "active" && (
                        <section aria-label="Evidence plan">
                          <h3>Evidence plan</h3>
                          <p>
                            {d.plan.selected.replaceAll("_", " ")} ·{" "}
                            {d.plan.validation}
                          </p>
                          {d.plan.meaning.intent && (
                            <small>Reported · {d.plan.meaning.intent}</small>
                          )}
                          {d.credit_conflict && (
                            <p>
                              Reported credit differs from the statement. Verify
                              the receipt.
                            </p>
                          )}
                          {d.plan.override && <p>{d.plan.override}</p>}
                          {d.internal_requests?.map((request) => (
                            <p key={request.question_id}>
                              Analyst · {request.explanation["en-IN"]}
                            </p>
                          ))}
                          {d.plan.candidates.map((candidate) => (
                            <details key={candidate.id}>
                              <summary>
                                {candidate.id.replaceAll("_", " ")} ·{" "}
                                {candidate.findings.join(", ")}
                              </summary>
                              {candidate.refs.map((ref) => (
                                <button
                                  key={ref.id}
                                  className="line"
                                  onClick={() => open(ref.document)}
                                >
                                  {ref.document} · {ref.field} · p. {ref.page}
                                </button>
                              ))}
                            </details>
                          ))}
                        </section>
                      )}
                      <small>Possible explanations</small>
                      <p>{d.suggestion?.hypotheses.join(" · ")}</p>
                      {d.messages.map((m, i) => (
                        <div className="bubble" key={i}>
                          {m.text}
                          <small>Borrower statement · unverified</small>
                        </div>
                      ))}
                      {d.review_note && <p>{d.review_note}</p>}
                      <p>Demo review aids · independent review pending</p>
                      {d.rules?.map((rule, i) => (
                        <div className="rule" key={i}>
                          {rule.url && (
                            <a href={rule.url} target="_blank" rel="noreferrer">
                              {rule.id
                                ? "RBI § " + rule.id + " · " + rule.version
                                : "Source check"}
                            </a>
                          )}
                          <p>
                            {rule.summary ??
                              "No applicable source available. Check the case scope and evidence."}
                          </p>
                          <Badge text={rule.status} />
                        </div>
                      ))}
                    </section>
                  )}
                  {r && <Review key={row.version} w={w} open={open} />}
                </div>
              </div>
            </>
          )}
          {tab === "Evidence" && (
            <Evidence key={kind} w={w} kind={kind} select={setKind} />
          )}
          {tab === "Conversation" && <Conversation w={w} />}
          {tab === "Timeline" && <Timeline w={w} open={open} />}
          {tab === "Activity" && (
            <section>
              <h3>Audit history</h3>
              {w.events.map((e) => (
                <div key={e.seq} className="line">
                  <span>
                    #{e.seq} · {e.transition}
                  </span>
                  <small>{new Date(e.at * 1000).toLocaleTimeString()}</small>
                </div>
              ))}
            </section>
          )}
        </>
      )}
    </>
  );
}
