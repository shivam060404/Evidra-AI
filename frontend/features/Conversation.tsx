import { useState } from "react";
import { useSpeech } from "../hooks/speech";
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
  const { stage, busy, listen, record } = useSpeech(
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
      {d.explanation && (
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
                  disabled={busy || w.working}
                  onChange={(e) => {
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
            I checked the amounts, dates and whether my reply says I gave or
            denied consent.
          </label>
          <button
            className="primary"
            disabled={!ok || busy || text.trim().length < 2 || w.working}
            onClick={() =>
              w.send("investigations/" + d.run + "/clarifications", {
                case: row.id,
                text,
                language: lang,
                recorded: spoken,
                speech_consent: spoken && consent,
                confirmed: true,
              })
            }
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
