import { useState, useEffect, useRef } from "react";
import type { Workspace } from "../hooks/workspace";
import type { Doc } from "../types";
import { download } from "../services/api";
import { Replacement } from "./Replacement";
import { titles, Badge } from "../components/ui";

function Page({ url }: { url: string }) {
  const canvas = useRef<HTMLCanvasElement>(null),
    [fallback, setFallback] = useState(false);
  useEffect(() => {
    let active = true;
    async function render() {
      try {
        const pdf = await import(
          /* webpackIgnore: true */ "/pdfjs/pdf.min.mjs" as string
        );
        pdf.GlobalWorkerOptions.workerSrc = "/pdfjs/pdf.worker.min.mjs";
        const page = await (await pdf.getDocument(url).promise).getPage(1);
        const viewport = page.getViewport({ scale: 1.6 });
        const el = canvas.current;
        if (active && el) {
          el.width = viewport.width;
          el.height = viewport.height;
          await page.render({ canvas: el, viewport }).promise;
        }
      } catch {
        if (active) setFallback(true);
      }
    }
    render();
    return () => {
      active = false;
    };
  }, [url]);
  return fallback ? (
    <iframe title="Source PDF" src={url + "#page=1"} />
  ) : (
    <canvas
      ref={canvas}
      className="w-full"
      role="img"
      aria-label="Original source document preview"
    />
  );
}
export function Evidence({
  w,
  kind,
  select,
}: {
  w: Workspace;
  kind: string;
  select: (k: string) => void;
}) {
  const row = w.row!;
  const [archived, setArchived] = useState("");
  const current = row.data.docs[kind];
  const history: Doc[] = [];
  let previous = current?.supersedes;
  while (previous && !history.some((doc) => doc.id === previous)) {
    const source: Doc | undefined = row.data.document_history?.[previous];
    if (!source) break;
    history.push(source);
    previous = source.supersedes;
  }

  const doc = history.find((entry) => entry.id === archived) ?? current;
  const active = doc === current;
  const [url, setUrl] = useState(""),
    [field, setField] = useState("fee"),
    [value, setValue] = useState(""),
    [reason, setReason] = useState("");
  useEffect(() => {
    let tmp = "",
      active = true;
    setUrl("");
    if (doc)
      w.request("documents/" + doc.id + "/file")
        .then((r) => r.blob())
        .then((b) => {
          if (active) {
            tmp = URL.createObjectURL(b);
            setUrl(tmp);
          }
        })
        .catch((e) => w.fail(e.message));
    return () => {
      active = false;
      if (tmp) URL.revokeObjectURL(tmp);
    };
  }, [doc?.id, w.request]);
  if (!doc) return <section>Waiting for sources…</section>;
  const editable = Object.keys(doc.fields || {}).filter((k) =>
    ["fee", "premium", "months", "rate", "instalments"].includes(k),
  );
  return (
    <section>
      <header>
        <select
          aria-label="Source document"
          value={kind}
          onChange={(e) => select(e.target.value)}
        >
          {Object.entries(titles).map(([k, title]) => (
            <option value={k} key={k}>
              {title}
            </option>
          ))}
        </select>
        {history.length > 0 && (
          <select
            aria-label="Source version"
            value={active ? "" : doc.id}
            onChange={(e) => setArchived(e.target.value)}
          >
            <option value="">Version {current.version} (current)</option>
            {history.map((entry) => (
              <option key={entry.id} value={entry.id}>
                Version {entry.version ?? 1}
              </option>
            ))}
          </select>
        )}
        <Badge text={doc.status} />
      </header>
      {doc.error && <p role="alert">{doc.error}</p>}
      <div className="split">
        <div className="paper">
          {url &&
            (doc.format && doc.format !== "pdf" ? (
              <img src={url} alt="Original source scan" className="w-full" />
            ) : (
              <Page key={url} url={url} />
            ))}
        </div>
        <div>
          <h3>Extracted fields</h3>
          <small>Version {doc.version ?? 1} · Page 1</small>
          <small>
            {active ? "Current" : "Archived"} · Layout{" "}
            {doc.format_version ?? "unconfirmed"} ·{" "}
            {doc.local_method === "tesseract"
              ? "Tesseract OCR"
              : doc.local_method === "pdf_text"
                ? "PDF text"
                : "Extraction method unavailable"}
          </small>
          {history.map((source) => (
            <button
              className="secondary"
              key={source.id}
              onClick={async () => {
                try {
                  await download(
                    await w.request("documents/" + source.id + "/file"),
                    kind +
                      "-v" +
                      (source.version ?? 1) +
                      "." +
                      (source.format ?? "pdf"),
                  );
                } catch (error) {
                  w.fail((error as Error).message);
                }
              }}
            >
              Download source version {source.version ?? 1}
            </button>
          ))}
          {active &&
            w.role === "analyst" &&
            row.data.replacement_kinds?.includes(kind) && (
              <Replacement key={doc.id} w={w} kind={kind} />
            )}
          {doc.mode && (
            <small>
              {doc.mode === "live" ? "Sarvam Extract" : "Fixture replay"} ·{" "}
              {doc.elapsed_ms} ms{" "}
              {doc.usage?.pages_processed === 1 ? "· 1 page processed" : ""}
            </small>
          )}
          {Object.entries(doc.fields || {}).map(([k, f]) => (
            <div className="line" key={k}>
              <div>
                {f.origin === "reported" ? (
                  <>
                    {k} · corrected
                    <small>
                      Prior value {f.supersedes?.value ?? "Unknown"} ·{" "}
                      {f.reason}
                    </small>
                  </>
                ) : (
                  (f.text ?? k)
                )}
                <small>
                  {f.origin} · {f.actor.slice(0, 8)} · Fact revision{" "}
                  {f.fact_revision ?? 1}
                  {f.local && <> · Local {f.local}</>}
                  {f.provider && f.provider !== "not_requested" && (
                    <> · Provider {f.provider}</>
                  )}
                  {f.confidence != null && (
                    <> · {(f.confidence * 100).toFixed(1)}% confidence</>
                  )}
                </small>
              </div>
              <b>{f.value ?? "Unknown"}</b>
            </div>
          ))}
          {url && (
            <a href={url} download={kind + "." + (doc.format ?? "pdf")}>
              Download original {(doc.format ?? "pdf").toUpperCase()}
            </a>
          )}
          {active && w.role === "analyst" && !!editable.length && (
            <details>
              <summary>Correct a field</summary>
              <select
                aria-label="Field to correct"
                value={editable.includes(field) ? field : editable[0]}
                onChange={(e) => setField(e.target.value)}
              >
                {editable.map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
              <input
                aria-label="Corrected value"
                placeholder="Corrected value"
                value={value}
                onChange={(e) => setValue(e.target.value)}
              />
              <input
                aria-label="Reason for correction"
                placeholder="Reason for correction"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
              <button
                className="primary"
                disabled={w.working || !value || reason.trim().length < 5}
                onClick={() =>
                  w.send("cases/" + row.id + "/corrections", {
                    kind,
                    field: editable.includes(field) ? field : editable[0],
                    value,
                    reason,
                  })
                }
              >
                Record correction
              </button>
            </details>
          )}
        </div>
      </div>
    </section>
  );
}
