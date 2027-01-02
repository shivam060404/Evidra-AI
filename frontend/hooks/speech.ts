import { useEffect, useRef, useState } from "react";
import type { Workspace } from "./workspace";

export function useSpeech(
  w: Workspace,
  language: string,
  consent: boolean,
  onDraft: (text: string) => void,
) {
  const [stage, setStage] = useState<
    "idle" | "requesting" | "recording" | "transcribing" | "playing"
  >("idle");
  const mic = useRef<MediaRecorder | null>(null);
  const player = useRef<HTMLAudioElement | null>(null);
  const generation = useRef(0);
  const timer = useRef<number | undefined>(undefined);
  const row = w.row!;
  function cancel() {
    generation.current++;
    window.clearTimeout(timer.current);
    player.current?.pause();
    const recorder = mic.current;
    mic.current = null;
    if (recorder?.state === "recording") recorder.stop();
    recorder?.stream.getTracks().forEach((track) => track.stop());
    setStage("idle");
  }
  useEffect(() => {
    setStage("idle");
    return () => {
      generation.current++;
      window.clearTimeout(timer.current);
      player.current?.pause();
      mic.current?.stream.getTracks().forEach((t) => t.stop());
      mic.current = null;
    };
  }, [row.id, row.data.run, row.data.question, row.data.messages.length]);
  async function request(audio = "") {
    if (!consent) throw Error("Speech consent required");
    const res = await w.request("cases/" + row.id + "/voice", {
      request_id: row.data.question_id,
      generation: row.data.generation,
      language,
      consent,
      audio,
    });
    return res.json();
  }
  async function listen() {
    if (stage === "playing") {
      player.current?.pause();
      generation.current++;
      setStage("idle");
      return;
    }
    const token = ++generation.current;
    setStage("playing");
    try {
      const { audio } = await request();
      if (token !== generation.current) return;
      const sound = new Audio("data:audio/wav;base64," + audio);
      player.current = sound;
      sound.onended = () => {
        if (token === generation.current) setStage("idle");
      };
      sound.onerror = () => {
        if (token === generation.current) setStage("idle");
      };
      await sound.play();
    } catch {
      if (token === generation.current) {
        setStage("idle");
        w.fail("Playback unavailable. Read the question below.");
      }
    }
  }
  async function record() {
    if (!consent) return;
    if (stage === "recording") {
      if (mic.current?.state === "recording") mic.current.stop();
      return;
    }
    const token = ++generation.current;
    setStage("requesting");
    let stream: MediaStream | undefined;
    const failed = () => {
      stream?.getTracks().forEach((t) => t.stop());
      if (token !== generation.current) return;
      generation.current++;
      setStage("idle");
      w.fail("Could not record or transcribe. Please type your reply.");
    };
    try {
      const mimeType = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/mp4",
        "audio/ogg;codecs=opus",
      ].find((type) => MediaRecorder.isTypeSupported(type));
      if (!mimeType) throw Error();
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (token !== generation.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const recorder = new MediaRecorder(stream, {
        mimeType,
        audioBitsPerSecond: 64000,
      });
      mic.current = recorder;
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onerror = failed;
      recorder.onstop = () => {
        recorder.stream.getTracks().forEach((t) => t.stop());
        if (token !== generation.current) return;
        window.clearTimeout(timer.current);
        setStage("transcribing");
        const blob = new Blob(chunks, { type: recorder.mimeType });
        if (!blob.size || blob.size > 1125000) return failed();
        const reader = new FileReader();
        reader.onerror = failed;
        reader.onload = async () => {
          if (token !== generation.current) return;
          try {
            const { text } = await request(String(reader.result).split(",")[1]);
            if (token === generation.current) {
              onDraft(text);
              setStage("idle");
            }
          } catch {
            failed();
          }
        };
        reader.readAsDataURL(blob);
      };
      recorder.start();
      setStage("recording");
      timer.current = window.setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, 15000);
    } catch {
      failed();
    }
  }
  return { stage, listen, record, cancel, busy: stage !== "idle" };
}
