"use client";

import { XIcon } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";

interface TagInputProps {
  id?: string;
  value: string[];
  onChange: (tags: string[]) => void;
  max?: number;
  maxLength?: number;
  placeholder?: string;
  invalid?: boolean;
}

/** Type a tag and press Enter or comma to add it. Backspace on an empty input removes the last. */
export function TagInput({
  id,
  value,
  onChange,
  max = 20,
  maxLength = 40,
  placeholder = "Type and press Enter",
  invalid,
}: TagInputProps) {
  const [draft, setDraft] = useState("");

  function add(raw: string) {
    const tag = raw.replace(/,/g, " ").replace(/\s+/g, " ").trim().slice(0, maxLength);
    setDraft("");
    if (!tag || value.length >= max) return;
    if (value.some((t) => t.toLowerCase() === tag.toLowerCase())) return;
    onChange([...value, tag]);
  }

  function remove(index: number) {
    onChange(value.filter((_, i) => i !== index));
  }

  return (
    <div className="flex flex-col gap-2">
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Added items">
          {value.map((tag, i) => (
            <li key={tag}>
              <Badge variant="secondary" className="gap-1 pr-1">
                {tag}
                <button
                  type="button"
                  onClick={() => remove(i)}
                  className="rounded-sm p-0.5 hover:bg-foreground/10"
                  aria-label={`Remove ${tag}`}
                >
                  <XIcon className="size-3" />
                </button>
              </Badge>
            </li>
          ))}
        </ul>
      )}
      <Input
        id={id}
        value={draft}
        maxLength={maxLength + 1}
        aria-invalid={invalid || undefined}
        disabled={value.length >= max}
        placeholder={value.length >= max ? `Maximum ${max} reached` : placeholder}
        onChange={(e) => {
          const next = e.target.value;
          if (next.endsWith(",")) add(next);
          else setDraft(next);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault(); // don't submit the form
            add(draft);
          } else if (e.key === "Backspace" && draft === "" && value.length > 0) {
            remove(value.length - 1);
          }
        }}
        onBlur={() => draft && add(draft)}
      />
      <p className="text-xs text-muted-foreground">
        {value.length}/{max} — press Enter or comma to add
      </p>
    </div>
  );
}
