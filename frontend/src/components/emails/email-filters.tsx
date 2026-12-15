"use client";

import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";

export interface EmailFilterState {
  search: string;
  classification: string;
  min_priority: string;
}

const EMPTY: EmailFilterState = {
  search: "",
  classification: "",
  min_priority: "",
};

export function EmailFilters({
  value,
  onChange,
  onSubmit,
  onReset,
}: {
  value: EmailFilterState;
  onChange: (v: EmailFilterState) => void;
  onSubmit: () => void;
  onReset?: () => void;
}) {
  return (
    <form
      className="panel grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-[1.5fr_1fr_1fr_auto_auto] lg:items-end"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <div className="space-y-1.5 sm:col-span-2 lg:col-span-1">
        <Label htmlFor="search" className="text-xs text-muted-foreground">
          Search
        </Label>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input
            id="search"
            className="rounded-xl pl-9"
            placeholder="Subject or sender..."
            value={value.search}
            onChange={(e) => onChange({ ...value, search: e.target.value })}
          />
        </div>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="classification" className="text-xs text-muted-foreground">
          Level
        </Label>
        <Select
          id="classification"
          className="rounded-xl"
          value={value.classification}
          onChange={(e) =>
            onChange({ ...value, classification: e.target.value })
          }
        >
          <option value="">All important</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="min_priority" className="text-xs text-muted-foreground">
          Min score
        </Label>
        <Select
          id="min_priority"
          className="rounded-xl"
          value={value.min_priority}
          onChange={(e) => onChange({ ...value, min_priority: e.target.value })}
        >
          <option value="">Any</option>
          <option value="90">90+ Critical</option>
          <option value="75">75+ High</option>
          <option value="45">45+ Medium</option>
        </Select>
      </div>
      <Button type="submit" className="rounded-xl bg-navy hover:bg-navy-soft">
        Apply
      </Button>
      <Button
        type="button"
        variant="ghost"
        className="rounded-xl text-brand hover:bg-brand-faint hover:text-brand"
        onClick={() => {
          onChange(EMPTY);
          onReset?.();
        }}
      >
        Reset
      </Button>
    </form>
  );
}
