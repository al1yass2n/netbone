import { useEffect, useId, useState } from "react";
import { Check, Copy, Info } from "lucide-react";
import type { BackboneDescription, DescriptionAction } from "../types";
import { componentColor } from "./NetworkPreview";

const TITLE = "What this backbone means";
const MAX_GROUP_SEGMENTS = 40;

/**
 * The live card under the preview counts. It leaves out the counts the tiles above already show,
 * and its group bar uses the graph's colors, largest group first.
 */
export function BackboneMeaning({ description, nodeCount, disabled, onAction }: {
  description: BackboneDescription;
  nodeCount: number;
  disabled?: boolean;
  onAction?: (action: DescriptionAction) => void;
}) {
  const titleId = useId();
  const rows = description.compact.filter((row) => row.label !== "Note");
  const notes = description.compact.filter((row) => row.label === "Note");
  const actions = description.actions ?? [];
  return (
    <section className="backbone-meaning" aria-labelledby={titleId}>
      <header>
        <h3 id={titleId}>{TITLE}</h3>
        <CopyButton text={description.text} label="Copy" />
      </header>
      <dl>
        {rows.map((row) => (
          <div key={row.label}>
            <dt>{row.label}</dt>
            <dd>
              {row.label === "Groups" && <GroupBar sizes={description.component_sizes} total={nodeCount} />}
              {row.text}
            </dd>
          </div>
        ))}
      </dl>
      {notes.length > 0 && (
        <ul className="backbone-meaning-notes">
          {notes.map((note, index) => {
            const action = onAction && actions.find((item) => item.note === index);
            return (
              <li key={index}>
                <Info size={15} aria-hidden="true" />
                <span>
                  {note.text}
                  {action && <> <button type="button" className="text-button" disabled={disabled} onClick={() => onAction(action)}>{action.label}</button></>}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** The whole description in Inspect & export, counts included, with a Copy button. */
export function BackboneDescriptionText({ description }: { description: BackboneDescription }) {
  const titleId = useId();
  const lines = description.lines.filter((line) => line.label !== "Note");
  const notes = description.lines.filter((line) => line.label === "Note").map((line) => line.text);
  return (
    <section className="backbone-description" aria-labelledby={titleId}>
      <header>
        <h3 id={titleId}>{TITLE}</h3>
        <CopyButton text={description.text} label="Copy text" />
      </header>
      {lines.map((line) => <p key={line.label}><strong>{line.label}.</strong> {line.text}</p>)}
      {notes.length > 0 && <p><strong>{notes.length === 1 ? "Note" : "Notes"}.</strong> {notes.join(" ")}</p>}
    </section>
  );
}

/** One bar for the kept groups, each as wide as its share of all nodes. The text beside it lists the sizes. */
function GroupBar({ sizes, total }: { sizes: number[]; total: number }) {
  if (!sizes.length || total <= 0) return null;
  return (
    <span className="group-bar" aria-hidden="true">
      {sizes.slice(0, MAX_GROUP_SEGMENTS).map((size, index) => (
        <span key={index} style={{ width: `${(100 * size) / total}%`, background: componentColor(index) }} />
      ))}
    </span>
  );
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState<"ready" | "copied" | "failed">("ready");
  useEffect(() => {
    if (state === "ready") return;
    const timer = window.setTimeout(() => setState("ready"), 2400);
    return () => window.clearTimeout(timer);
  }, [state]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed");
    }
  }

  return (
    <>
      <button type="button" className="button copy-button" onClick={() => void copy()}>
        {state === "copied" ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
        {state === "copied" ? "Copied" : state === "failed" ? "Select the text to copy" : label}
      </button>
      <span className="visually-hidden" role="status">{state === "copied" ? "Description copied" : ""}</span>
    </>
  );
}
