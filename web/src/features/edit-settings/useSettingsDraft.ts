import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useCallback, useMemo, useState } from "react";

import {
  type Draft,
  type FieldSpec,
  type Preset,
  type Settings,
  sameValue,
  savedValue,
  settingsKeys,
  toPatch,
} from "@/entities/settings";
import { api, ApiError, call } from "@/shared/api";

export interface SettingsDraft {
  saved: Settings;
  draft: Draft;
  dirtyCount: number;
  fieldErrors: Readonly<Record<string, string>>;
  /** The server has a newer version than the one being edited (412, or a save in another tab). */
  conflict: boolean;
  /** Saved changes that wait for an engine restart. */
  restartPending: number;
  restartPaths: readonly string[];
  saving: boolean;
  saveError: string;
  setField: (path: string, value: unknown) => void;
  applyPreset: (preset: Preset) => void;
  discard: () => void;
  save: () => void;
  clearRestart: () => void;
}

export function useSettingsDraft(saved: Settings, fields: readonly FieldSpec[]): SettingsDraft {
  const client = useQueryClient();
  const [draft, setDraft] = useState<Record<string, unknown>>({});
  const [baseVersion, setBaseVersion] = useState(saved.version);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [conflict412, setConflict412] = useState(false);
  const [restartPending, setRestartPending] = useState(0);
  const dirtyCount = Object.keys(draft).length;

  const setField = useCallback(
    (path: string, value: unknown) => {
      setDraft((current) =>
        sameValue(value, savedValue(saved.values, path)) ? without(current, path) : { ...current, [path]: value },
      );
      setFieldErrors((current) => without(current, path));
      if (dirtyCount === 0) setBaseVersion(saved.version);
    },
    [saved, dirtyCount],
  );

  const mutation = useMutation({
    mutationFn: () =>
      call(api.PATCH("/api/v1/settings", { body: toPatch(draft), headers: { "If-Match": `"${baseVersion}"` } })),
    onSuccess: (update) => {
      client.setQueryData(settingsKeys.current, update.settings);
      void client.invalidateQueries({ queryKey: settingsKeys.history });
      setRestartPending((n) => n + update.changes.filter((c) => c.apply_level === "engine_restart").length);
      setDraft({});
      setFieldErrors({});
      setBaseVersion(update.settings.version);
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 422) setFieldErrors({ ...error.fieldErrors });
      if (error instanceof ApiError && error.status === 412) setConflict412(true);
    },
  });

  const restartPaths = useMemo(() => {
    const restart = new Set(fields.filter((f) => f.apply_level === "engine_restart").map((f) => f.path));
    return Object.keys(draft).filter((path) => restart.has(path));
  }, [draft, fields]);

  return {
    saved,
    draft,
    dirtyCount,
    fieldErrors,
    conflict: conflict412 || (dirtyCount > 0 && saved.version !== baseVersion),
    restartPending,
    restartPaths,
    saving: mutation.isPending,
    saveError: mutation.isError && !(mutation.error instanceof ApiError && [412, 422].includes(mutation.error.status)) ? mutation.error.message : "",
    setField,
    applyPreset: (preset) => {
      for (const [name, value] of Object.entries(preset.values)) setField(`detection.${name}`, value);
    },
    discard: () => {
      setDraft({});
      setFieldErrors({});
      setConflict412(false);
      setBaseVersion(saved.version);
    },
    save: () => mutation.mutate(),
    clearRestart: () => setRestartPending(0),
  };
}

function without<T>(record: Readonly<Record<string, T>>, key: string): Record<string, T> {
  return Object.fromEntries(Object.entries(record).filter(([k]) => k !== key));
}
