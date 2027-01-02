import { useState } from "react";
import { useSpeech } from "../hooks/speech";
import { download } from "../services/api";
import { Mic, Volume2 } from "lucide-react";
import type { Workspace } from "../hooks/workspace";
export function Conversation({ w }: { w: Workspace }) {
  return (
    <ReplyPanel key={w.row?.data.question_id ?? w.row?.data.question} w={w} />
  );
}
function ReplyPanel({ w }: { w: Workspace }) {
  const row = w.row!,
    d = row.data;
  const [lang, setLang] = useState("hi-IN"),
    [text, setText] = useState(""),
    [ok, setOk] = useState(false),
    [consent, setConsent] = useState(false),
    [spoken, setSpoken] = useState(false);
  const { stage, busy, listen, record, cancel } = useSpeech(
    w,
    lang,
    consent,
    (value) => {
      setText(value);
      setSpoken(true);
      setOk(false);
    },
  );
  const recording = stage === "recording";
  const [attachment, setAttachment] = useState<File>();
  const [reading, setReading] = useState(false);
  async function confirm() {
    if (attachment && d.can_attach && attachment.size > 1_050_000) {
      w.fail("The attachment exceeds the size limit.");
      return;
    }
    setReading(true);
    try {
      const encoded =
        d.can_attach && attachment
          ? btoa(
              Array.from(new Uint8Array(await attachment.arrayBuffer()), (n) =>
                String.fromCharCode(n),
              ).join(""),
            )
          : undefined;
      await w.send(
        d.generation
          ? "requests/" + d.question_id + "/responses"
          : "investigations/" + d.run + "/clarifications",
        {
          generation: d.generation,
          case: row.id,
          text,
          language: lang,
          recorded: spoken,
          transcript_checked: spoken && ok,
          speech_consent: spoken && consent,
          confirmed: true,
          attachment: encoded,
        },
      );
    } catch {
      w.fail("Could not read the selected attachment.");
    } finally {
      setReading(false);
    }
  }
  return (
    <section className="conversation">
      <header>
        <h3>Borrower conversation</h3>
        <select
          disabled={busy || w.working || spoken}
          aria-label="Conversation language"
          value={lang}
          onChange={(e) => {
            setLang(e.target.value);
            setSpoken(false);
            setOk(false);
          }}
        >
          <option value="hi-IN">हिन्दी</option>
          <option value="en-IN">English</option>
        </select>
      </header>
      <p>
        Use synthetic information only. Never share passwords, PINs or OTPs.
      </p>
      {d.question && d.explanation && (
        <div className="bubble" lang={lang}>
          {d.explanation[lang]}
        </div>
      )}
      {d.messages.map((m, i) => (
        <div key={i} className="bubble reply">
          {m.text}
          <small>
            Reported by borrower ·{" "}
            {m.recorded ? "confirmed transcript" : "typed reply"}
          </small>
          {m.attachment_id && (
            <button
              className="secondary"
              onClick={async () => {
                try {
                  const response = await w.request(
                    "documents/" + m.attachment_id + "/file",
                  );
                  const name = response.headers
                    .get("content-disposition")
                    ?.match(/filename="([^"]+)"/)?.[1];
                  await download(response, name ?? "reported-evidence");
                } catch (error) {
                  w.fail((error as Error).message);
                }
              }}
            >
              Download reported attachment
            </button>
          )}
        </div>
      ))}
      {d.question && !d.busy && w.role === "borrower" ? (
        <>
          {w.mode === "live" ? (
            <>
              <label>
                <input
                  type="checkbox"
                  checked={consent}
                  disabled={w.working || reading}
                  onChange={(e) => {
                    if (!e.target.checked) cancel();
                    setConsent(e.target.checked);
                    if (!e.target.checked && spoken) {
                      setSpoken(false);
                      setText("");
                      setOk(false);
                    }
                  }}
                />{" "}
                I consent to Sarvam speech processing only.
              </label>
              <button
                className="secondary"
                disabled={
                  !consent || w.working || (busy && stage !== "playing")
                }
                onClick={listen}
              >
                <Volume2 size={16} />{" "}
                {stage === "playing" ? "Stop playback" : "Listen"}
              </button>{" "}
              <button
                className="secondary"
                disabled={
                  !consent || w.working || (busy && !recording) || !!text
                }
                onClick={record}
              >
                <Mic size={16} />{" "}
                {recording ? "Stop recording" : "Record up to 15s"}
              </button>
            </>
          ) : (
            <small>Replay mode · typed replies only</small>
          )}
          <small role="status">
            {stage === "requesting"
              ? "Waiting for microphone access…"
              : stage === "recording"
                ? "Recording. Uncheck consent to discard."
                : stage === "transcribing"
                  ? "Transcribing…"
                  : spoken
                    ? "Check the transcript before confirming. Withdrawing speech consent clears this draft."
                    : text && consent
                      ? "Clear the draft to record again."
                      : ""}
          </small>
          <textarea
            aria-label="Borrower reply"
            lang={lang}
            disabled={busy || w.working}
            value={text}
            placeholder="अपना जवाब लिखें / Type your response"
            maxLength={500}
            onChange={(e) => {
              setText(e.target.value);
              if (!e.target.value) setSpoken(false);
              setOk(false);
            }}
          />
          <label>
            <input
              type="checkbox"
              checked={ok}
              disabled={busy || w.working}
              onChange={(e) => setOk(e.target.checked)}
            />{" "}
            {lang === "hi-IN"
              ? "मैंने रकम, तारीख, संबंधित शुल्क और सहमति या इनकार की पुष्टि की है।"
              : "I checked the amount, date, charge and whether I gave or denied consent."}
          </label>
          {d.can_attach && (
            <label>
              Approved synthetic attachment (optional)
              <input
                type="file"
                accept="application/pdf,image/jpeg,image/png"
                disabled={busy || w.working || reading}
                onChange={(event) => setAttachment(event.target.files?.[0])}
              />
            </label>
          )}
          {d.attachment_notice && <p role="status">{d.attachment_notice}</p>}
          <button
            className="primary"
            disabled={
              !ok || busy || reading || text.trim().length < 2 || w.working
            }
            onClick={confirm}
          >
            Confirm reply
          </button>
        </>
      ) : (
        <p>
          {d.question && d.busy
            ? "Reply saved. Awaiting review."
            : d.question
              ? w.restricted
                ? "Waiting for the assigned borrower."
                : "Switch to borrower to respond."
              : "No open question."}
        </p>
      )}
    </section>
  );
}
