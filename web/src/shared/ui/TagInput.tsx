import { X } from "lucide-react";
import { useState, type KeyboardEvent } from "react";

export interface TagInputProps {
  id: string;
  value: readonly string[];
  onChange: (value: string[]) => void;
  placeholder?: string;
  removeLabel: (tag: string) => string;
  describedBy?: string;
}

/** Enter or comma adds the typed text as a tag; Backspace on an empty input removes the last. */
export function TagInput({ id, value, onChange, placeholder, removeLabel, describedBy }: TagInputProps) {
  const [text, setText] = useState("");
  const add = () => {
    const tag = text.trim();
    if (tag && !value.includes(tag)) onChange([...value, tag]);
    setText("");
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      add();
    } else if (event.key === "Backspace" && !text && value.length > 0) {
      onChange(value.slice(0, -1));
    }
  };
  return (
    <div className="flex min-h-10 flex-wrap items-center gap-2 rounded-sm border border-border-strong bg-surface px-2 py-1.5 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent-strong">
      {value.map((tag) => (
        <span key={tag} className="inline-flex items-center gap-1 rounded-sm bg-surface-muted px-2 py-0.5 text-meta">
          {tag}
          <button type="button" aria-label={removeLabel(tag)} onClick={() => onChange(value.filter((t) => t !== tag))} className="text-text-tertiary hover:text-text">
            <X aria-hidden size={12} />
          </button>
        </span>
      ))}
      {/* unslop-anything-ignore placeholder-label: labelled by the caller through htmlFor={id} */}
      <input
        id={id}
        value={text}
        placeholder={placeholder}
        aria-describedby={describedBy}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={onKeyDown}
        onBlur={add}
        // unslop-anything-ignore focus-removed: the wrapper above draws the ring (focus-within)
        className="min-w-32 flex-1 bg-transparent px-1 text-body text-text outline-none focus-visible:outline-none placeholder:text-text-tertiary"
      />
    </div>
  );
}
