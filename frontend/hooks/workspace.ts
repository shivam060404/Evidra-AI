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
    if (!mode || locked || working) return;
    let active = true;
    let fetching = false;
    let cursor = "";
    let delay = 1200;
    let timer: ReturnType<typeof setTimeout>;
    let busy = false;
    async function refresh() {
      if (!active || fetching || document.hidden) return;
      fetching = true;
      try {
        const path = id ? "cases/" + id : "workspace";
        const response = await request(path + "/changes?after=" + cursor);
        if (!active) return;
        if (response.status === 204) {
          delay = busy ? 1200 : Math.min(delay * 2, 15000);
          return;
        }
        const update = await response.json();
        if (!active) return;
        cursor = update.cursor;
        delay = 1200;
        if (!id) {
          setList(update.list);
          setPortfolio(update.portfolio);
        } else {
          const current: Detail = update.row;
          setRow(current);
          busy =
            !!current.data.busy ||
            ["Executing", "Reconciling"].includes(current.status) ||
            Object.values(current.data.docs ?? {}).some((d) =>
              ["queued", "processing", "validating"].includes(d.status),
            );
          if (update.events) {
            setEvents((old) =>
              update.resync
                ? update.events
                : [
                    ...update.events,
                    ...old.filter(
                      (e) =>
                        !update.events.some(
                          (n: { seq: number }) => n.seq === e.seq,
                        ),
                    ),
                  ],
            );
          }
        }
      } catch (e) {
        if (active) {
          const status = (e as { status?: number }).status;
          delay = Math.min(delay * 2, 15000);
          if (status === 401 || status === 403 || status === 404) {
            clear();
            setList([]);
            setPortfolio(undefined);
            if (restricted && status === 401) setLocked(true);
          }
          setError((e as Error).message);
        }
      } finally {
        fetching = false;
        if (active && !document.hidden) timer = setTimeout(refresh, delay);
      }
    }
    refresh();
    function visibility() {
      clearTimeout(timer);
      delay = 1200;
      if (!document.hidden) void refresh();
    }
    document.addEventListener("visibilitychange", visibility);
    return () => {
      active = false;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", visibility);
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
