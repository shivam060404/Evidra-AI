import { ArrowUpRight } from "lucide-react";
import type { Doc } from "../types";
import { money } from "../components/ui";

const sources = [
  ["kfs", "KFS"],
  ["agreement", "Agreement"],
  ["statement", "Statement"],
] as const;

export function Comparison({
  docs,
  open,
}: {
  docs: Record<string, Doc>;
  open: (kind: string) => void;
}) {
  return (
    <section className="comparison">
      <h3>Processing fee comparison</h3>
      <div>
        {sources.map(([kind, label]) => {
          const field = docs[kind]?.fields?.fee;
          return (
            <button
              key={kind}
              disabled={!field}
              onClick={() => open(kind)}
              aria-label={"Inspect " + label + " processing fee"}
            >
              <span>
                {label}
                <ArrowUpRight size={15} />
              </span>
              <strong>
                {field?.value == null ? "Unknown" : money(field.value)}
              </strong>
              {field && (
                <small>
                  Page {field.page} · {field.origin} · {field.actor.slice(0, 8)}
                </small>
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}
