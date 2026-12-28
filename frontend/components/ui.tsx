import { useState } from "react";
import { DocumentArt } from "./DocumentArt";
import {
  ShieldCheck,
  Search,
  FolderOpen,
  ArrowUpRight,
  ArrowRight,
  FileSearch,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import type { Workspace } from "../hooks/workspace";
export const money = (n?: string | null) =>
  n == null
    ? "—"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 0,
        maximumFractionDigits: 2,
      }).format(Number(n));
export const titles: Record<string, string> = {
  sanction: "Sanction letter",
  kfs: "Key Facts Statement",
  agreement: "Loan agreement",
  insurance: "Insurance schedule",
  statement: "Disbursement statement",
  schedule: "Repayment schedule",
};
export function Badge({ text }: { text: string }) {
  return (
    <span
      className={
        "badge " +
        (["Verified", "Closed", "ready", "verified", "satisfied"].includes(text)
          ? "good"
          : "")
      }
    >
      <i />
      {text.replace(/([a-z])([A-Z])/g, "$1 $2")}
    </span>
  );
}
export function Queue({ w, inbox }: { w: Workspace; inbox: boolean }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const all = w.list.filter(
    (x) => !inbox || ["Review", "Verified"].includes(x.status),
  );
  const rows = all.filter(
    (r) =>
      (!status || r.status === status) &&
      [r.id, r.loan, r.variant, r.owner].some((v) =>
        v.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  );
  return (
    <>
      <header className="queue-heading">
        <div>
          <h1>{inbox ? "Review inbox" : "Investigations"}</h1>
          <p>
            {inbox
              ? "Review findings and decide which actions to authorize."
              : "Follow the evidence from source documents to verified outcomes."}
          </p>
        </div>
        <small className="scope">
          <ShieldCheck size={15} /> Synthetic workspace
        </small>
      </header>
      {!inbox && w.role === "analyst" && (
        <section className="library">
          <div className="hero">
            <div className="hero-visual" aria-hidden="true">
              <DocumentArt />
            </div>
            <div className="eyebrow">MSME lending · Case library</div>
            <h2>
              Trace a loan
              <br />
              <em>disbursement.</em>
            </h2>
            <p>
              Choose a case to compare six financial documents, investigate
              discrepancies and collect borrower evidence.
            </p>
          </div>
          <h3 className="scenario-heading">Start an investigation</h3>
          <div className="cards">
            {["disputed", "clean", "ambiguous"].map((v, i) => {
              const Icon = [FileSearch, CheckCircle2, AlertCircle][i];
              return (
                <button
                  disabled={w.working || !w.mode}
                  key={v}
                  onClick={() => w.send("cases", { variant: v })}
                >
                  <i>
                    <Icon size={23} />
                  </i>
                  <ArrowUpRight size={19} />
                  <strong>
                    {
                      [
                        "Disputed charges",
                        "Matching terms",
                        "Unreadable credit",
                      ][i]
                    }
                  </strong>
                  <span>
                    {
                      [
                        "Check fee and insurance deductions",
                        "Verify a consistent disbursement",
                        "Review an unclear statement",
                      ][i]
                    }
                  </span>
                </button>
              );
            })}
          </div>
        </section>
      )}
      {w.portfolio && w.role !== "borrower" && w.list.length > 0 && (
        <div className="stats">
          <div>
            <small>Itemized · INR</small>
            <strong>{money(w.portfolio.deductions)}</strong>
          </div>
          <div>
            <small>Under review</small>
            <strong>{money(w.portfolio.review)}</strong>
          </div>
          <div>
            <small>Verified adjustments</small>
            <strong>{money(w.portfolio.verified)}</strong>
          </div>
          <div>
            <small>Awaiting figures</small>
            <strong>{w.portfolio.incomplete}</strong>
          </div>
        </div>
      )}
      <section className="history">
        <header>
          <h3>
            {inbox ? "Awaiting review" : "Case history"}{" "}
            <span>{rows.length}</span>
          </h3>
          <div className="filters">
            <label>
              <Search size={16} />
              <input
                type="search"
                aria-label="Search cases"
                placeholder="Search cases"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <select
              aria-label="Filter by status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">All statuses</option>
              {[...new Set(all.map((x) => x.status))].map((v) => (
                <option key={v} value={v}>
                  {v.replace(/([a-z])([A-Z])/g, "$1 $2")}
                </option>
              ))}
            </select>
          </div>
        </header>
        {!!rows.length && (
          <div className="tableRow headings" aria-hidden="true">
            <span>Loan</span>
            <span>Case</span>
            <span>Status</span>
            <span>Owner</span>
          </div>
        )}
        {!rows.length && (
          <p className="empty">
            <FolderOpen size={28} />
            {all.length
              ? "No cases match your filters."
              : inbox
                ? "Cases appear here when an investigation reaches review."
                : w.restricted
                  ? "No cases assigned yet."
                  : "No cases yet. Open a case as an analyst to get started."}
          </p>
        )}
        {rows.map((r) => (
          <button
            className="tableRow"
            key={r.id}
            onClick={() => w.choose(r.id)}
          >
            <strong>{r.loan}</strong>
            <span>
              {r.variant} · {r.id.slice(0, 6)}
            </span>
            <Badge text={r.status} />
            <span>{r.owner}</span>
            <ArrowRight size={17} />
          </button>
        ))}
      </section>
    </>
  );
}
