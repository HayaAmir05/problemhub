import { SearchIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

/** Plain GET form -> /problems?q=… Works without JavaScript and produces shareable URLs. */
export function SearchBar({
  defaultValue = "",
  hidden = {},
  size = "default",
}: {
  defaultValue?: string;
  hidden?: Record<string, string | undefined>;
  size?: "default" | "lg";
}) {
  return (
    <form action="/problems" method="get" role="search" className="flex w-full gap-2">
      {Object.entries(hidden).map(([k, v]) => (v ? <input key={k} type="hidden" name={k} value={v} /> : null))}
      <label htmlFor="q" className="sr-only">Search problems</label>
      <Input
        id="q"
        name="q"
        type="search"
        maxLength={200}
        defaultValue={defaultValue}
        placeholder="Search problems, e.g. inventory, clinic queue, attendance"
        className={size === "lg" ? "h-11 text-base" : undefined}
      />
      <Button type="submit" size={size}>
        <SearchIcon /> Search
      </Button>
    </form>
  );
}
