"use client";
import { useState } from "react";
import {
  Layers3,
  Inbox,
  Landmark,
  ShieldCheck,
  RotateCcw,
  ScanSearch,
  UserRound,
  ChevronRight,
} from "lucide-react";
import { useWorkspace } from "../hooks/workspace";
import { Queue } from "../components/ui";
import { Operations } from "../features/Insights";
import { Investigation } from "../features/Investigation";
export default function Home() {
  const w = useWorkspace(),
    [inbox, setInbox] = useState(false),
    [invitationLogin, setInvitationLogin] = useState(false);
  if (w.locked)
    return (
      <main className="max-w-lg mx-auto">
        <section className="hero">
          <div className="brand">
            <ScanSearch size={29} />
            Evidra <em>AI</em>
          </div>
          <h2>Private workspace</h2>
          <p>Sign in to your assigned synthetic loan cases.</p>
          <form
            key={String(invitationLogin)}
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const fields = new FormData(form);
              void w.login(
                invitationLogin
                  ? { invitation: String(fields.get("code") || "").trim() }
                  : {
                      email: String(fields.get("email") || ""),
                      password: String(fields.get("password") || ""),
                    },
              );
            }}
          >
            {invitationLogin ? (
              <label>
                Invitation code
                <input
                  name="code"
                  required
                  type="password"
                  autoComplete="off"
                  className="text-slate-900"
                />
              </label>
            ) : (
              <>
                <label>
                  Email
                  <input
                    name="email"
                    required
                    type="email"
                    autoComplete="username"
                    className="text-slate-900"
                  />
                </label>
                <label>
                  Password
                  <input
                    name="password"
                    required
                    type="password"
                    autoComplete="current-password"
                    className="text-slate-900"
                  />
                </label>
              </>
            )}
            {w.error && <p role="alert">{w.error}</p>}
            <button className="primary" disabled={w.working}>
              Sign in
            </button>
          </form>
          <button
            type="button"
            className="secondary"
            onClick={() => setInvitationLogin(!invitationLogin)}
          >
            {invitationLogin
              ? "Use email and password"
              : "Use an invitation code"}
          </button>
        </section>
      </main>
    );
  return (
    <div className="shell">
      <a className="skip" href="#workspace">
        Skip to workspace
      </a>
      <aside className="rail">
        <div className="brand">
          <ScanSearch size={29} />
          Evidra <em>AI</em>
        </div>
        <nav aria-label="Workspace">
          <button
            aria-pressed={!inbox}
            className={!inbox ? "selected" : ""}
            onClick={() => {
              if (inbox && !w.restricted) w.setRole("analyst");
              setInbox(false);
              w.clear();
            }}
          >
            <Layers3 size={19} /> Cases
          </button>
          {(!w.restricted || w.role === "reviewer") && (
            <button
              aria-pressed={inbox}
              className={inbox ? "selected" : ""}
              onClick={() => {
                setInbox(true);
                w.clear();
                w.setRole("reviewer");
              }}
            >
              <Inbox size={19} /> Review inbox
            </button>
          )}
        </nav>
        <div className="rail-note">
          <ShieldCheck size={19} />
          <span>
            Banking sandbox<small>Synthetic records only</small>
          </span>
        </div>
      </aside>
      <div className="content">
        <div className="top">
          <div className="crumb">
            Workspace <ChevronRight size={14} />
            <b>{inbox ? "Review inbox" : w.id ? "Case file" : "Cases"}</b>
          </div>
          <Landmark size={19} />
          {w.restricted ? (
            <strong>{w.bank}</strong>
          ) : (
            <select
              aria-label="Tenant"
              value={w.bank}
              onChange={(e) => w.setBank(e.target.value)}
            >
              <option>Aster Bank</option>
              <option>Nila Bank</option>
            </select>
          )}
          <small className="mode">{w.mode || "Connecting"}</small>
          <UserRound size={17} />
          {w.restricted ? (
            <>
              <strong className="capitalize">{w.role}</strong>
              <button
                className="secondary"
                onClick={async () => {
                  try {
                    await w.request("session/logout", {});
                    location.reload();
                  } catch (e) {
                    w.fail((e as Error).message);
                  }
                }}
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <select
                aria-label="Demo role"
                value={w.role}
                onChange={(e) => {
                  setInbox(false);
                  w.setRole(e.target.value);
                }}
              >
                <option value="analyst">Analyst</option>
                <option value="borrower">Borrower</option>
                <option value="reviewer">Reviewer</option>
              </select>
              <button
                aria-label="Reset demo"
                title="Start fresh session"
                onClick={async () => {
                  if (confirm("Start a fresh isolated session?")) {
                    await w.request("session?reset=true", {});
                    location.reload();
                  }
                }}
              >
                <RotateCcw size={16} />
              </button>
            </>
          )}
        </div>
        <main id="workspace">
          {w.error && <p role="alert">{w.error}</p>}
          {w.id ? (
            w.row ? (
              <Investigation key={w.id + w.role} w={w} />
            ) : (
              <p>Opening case…</p>
            )
          ) : (
            <>
              <Queue key={w.role + w.bank + inbox} w={w} inbox={inbox} />
              {w.restricted && w.role === "reviewer" && <Operations w={w} />}
            </>
          )}
        </main>
        <footer>
          <ShieldCheck size={16} /> Banking sandbox · Synthetic records only ·
          No live financial actions
        </footer>
      </div>
    </div>
  );
}
