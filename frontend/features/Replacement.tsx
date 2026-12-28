import { useState } from "react";
import type { Workspace } from "../hooks/workspace";
import type { Doc } from "../types";
import { download } from "../services/api";

export function Replacement({ w, kind }: { w: Workspace; kind: string }) {
  const [file, setFile] = useState<File>();
  const [reading, setReading] = useState(false);
  const row = w.row!;
  const history: Doc[] = [];
  let previous = row.data.docs[kind].supersedes;
  while (previous && !history.some((doc) => doc.id === previous)) {
    const source: Doc | undefined = row.data.document_history?.[previous];
    if (!source) break;
    history.push(source);
    previous = source.supersedes;
  }

  async function submit() {
    if (!file) return;
    if (file.size > 1_050_000) {
      w.fail("The file exceeds the replacement size limit.");
      return;
    }
    setReading(true);
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const pdf = btoa(
        Array.from(bytes, (byte) => String.fromCharCode(byte)).join(""),
      );
      await w.send("cases/" + row.id + "/documents/replacement", { kind, pdf });
    } catch {
      w.fail("Could not read the selected file.");
    } finally {
      setReading(false);
    }
  }

  return (
    <details>
      <summary>Replace synthetic PDF</summary>
      <p>
        Use a synthetic PDF, JPEG, or PNG approved by the workspace operator.
        The prior source stays in case history.
      </p>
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
      <label>
        Replacement PDF
        <input
          type="file"
          accept="application/pdf,image/jpeg,image/png"
          onChange={(e) => setFile(e.target.files?.[0])}
        />
      </label>
      {row.data.replacement_notice && (
        <p role="status">{row.data.replacement_notice}</p>
      )}
      <button
        className="secondary"
        disabled={!file || reading || w.working}
        onClick={submit}
      >
        Register replacement
      </button>
    </details>
  );
}
