import { useState, useEffect, useMemo, useRef } from "react";
import { service } from "../services/api";
import type { Detail, Summary, Send } from "../types";
export function useWorkspace() {
  const [bank, setBankState] = useState("Aster Bank"),
    [role, setRoleState] = useState("analyst"),
    [id, setId] = useState(""),
    [row, setRow] = useState<Detail>(),
    [list, setList] = useState<Summary[]>([]),
    [error, setError] = useState(""),
    [mode, setMode] = useState(""),
    [working, setWorking] = useState(false),
    [events, setEvents] = useState<
      { seq: number; transition: string; at: number }[]
    >([]);
  const [restricted, setRestricted] = useState(false);
  const [locked, setLocked] = useState(false);
  const request = useMemo(() => service(bank, role), [bank, role]);
  const [portfolio, setPortfolio] = useState<{
    deductions: string;
    review: string;
    verified: string;
    incomplete: number;
  }>();
  const epoch = useRef(0);
  function applySession(s: {
    private?: boolean;
    role?: string;
    tenants: string[];
    mode: string;
  }) {
    setRestricted(!!s.private);
    setLocked(!!s.private && !s.role);
    if (s.role) {
      setRoleState(s.role);
      setBankState(s.tenants[0]);
    }
    setMode(s.mode);
    setError("");
  }
  useEffect(() => {
    request("session", {})
      .then((x) => x.json())
      .then(applySession)
      .catch((e) => setError(e.message));
  }, []);
  function clear() {
    epoch.current++;
    setRow(undefined);
    setId("");
    setEvents([]);
    setError("");
  }
  useEffect(() => {
    if (!mode || locked) return;
    let active = true;
    let fetching = false;
    let cursor = 0;
    async function refresh() {
      if (fetching) return;
      fetching = true;
      try {
        const rows = await (await request("cases")).json();
        if (!active) return;
        setList(rows);
        if (!id && role !== "borrower") {
          const totals = await (await request("portfolio")).json();
          if (active) setPortfolio(totals);
        }
        if (id) {
          const current: Detail = await (await request("cases/" + id)).json();
          if (!active) return;
          setRow(current);
          if (role !== "borrower") {
            const s = await (
              await request("cases/" + id + "/events?after=" + cursor)
            ).text();
            if (active && s) {
              const batch = s
                .split("\n")
                .filter((l) => l.startsWith("data: "))
                .map((l) => JSON.parse(l.slice(6)));
              if (batch.length) {
                cursor = batch[batch.length - 1].seq;
                const newest = batch.reverse();
                setEvents((previous) => [
                  ...newest,
                  ...previous.filter(
                    (e) => e.seq < newest[newest.length - 1].seq,
                  ),
                ]);
              }
            }
          }
        }
      } catch (e) {
        if (active) {
          if (restricted && (e as { status?: number }).status === 401) {
            clear();
            setList([]);
            setPortfolio(undefined);
            setLocked(true);
          }
          setError((e as Error).message);
        }
      } finally {
        fetching = false;
      }
    }
    refresh();
    const timer = setInterval(refresh, 1800);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [mode, request, id, working, locked, restricted]);
  const send: Send = async (path, payload = {}) => {
    setWorking(true);
    setError("");
    const token = epoch.current;
    try {
      const result = await (
        await request(path, {
          ...(row && path !== "cases" ? { version: row.version } : {}),
          ...payload,
        })
      ).json();
      if (token !== epoch.current) return;
      if (path === "cases") {
        clear();
        setId(result.id);
        if (mode === "replay")
          await request("cases/" + result.id + "/documents", { version: 1 });
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setWorking(false);
    }
  };
  return {
    restricted,
    locked,
    login: async (
      credentials: { invitation: string } | { email: string; password: string },
    ) => {
      setWorking(true);
      try {
        applySession(
          await (
            await request(
              "invitation" in credentials
                ? "session/login"
                : "session/login/account",
              credentials,
            )
          ).json(),
        );
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setWorking(false);
      }
    },
    bank,
    role,
    id,
    row,
    list,
    portfolio,
    error,
    mode,
    working,
    request,
    send,
    events,
    clear,
    fail: setError,
    choose: (value: string) => {
      clear();
      setId(value);
    },
    setRole: (s: string) => {
      if (restricted || s === role) return;
      epoch.current++;
      setPortfolio(undefined);
      setList([]);
      setRow(undefined);
      setEvents([]);
      setError("");
      setRoleState(s);
    },
    setBank: (s: string) => {
      clear();
      setList([]);
      setPortfolio(undefined);
      setBankState(s);
    },
  };
}
export type Workspace = ReturnType<typeof useWorkspace>;
