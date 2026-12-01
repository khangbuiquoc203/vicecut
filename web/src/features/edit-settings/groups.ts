import type { FieldSpec } from "@/entities/settings";

export interface FieldGroup {
  key: string;
  basic: FieldSpec[];
  advanced: FieldSpec[];
}

/** How fields are grouped on screen (layout only; limits and levels come from the schema). */
const LAYOUT: Readonly<Record<string, readonly (readonly [string, string])[]>> = {
  ai: [
    ["transcription", "transcribe_enabled whisper_model whisper_device whisper_compute_type language vocabulary secondary_models vocal_isolation"],
    ["model", "judge_provider llm_base_url llm_model llm_timeout_s min_viral_score vision_model llm_parallel"],
    ["hook", "hook_strategy hook_candidates hook_max_chars hook_generate_temperature hook_select_temperature hook_banned_terms hook_min_quote_similarity hook_model"],
    ["subtitles", "subtitle_ai_review subtitle_censor subtitle_extra_profanity subtitle_model"],
  ],
};

export function groupFields(section: string, fields: readonly FieldSpec[]): FieldGroup[] {
  const layout = LAYOUT[section] ?? [["main", fields.map((f) => f.name).join(" ")]];
  return layout.map(([key, names]) => {
    const wanted = new Set(names.split(" "));
    const members = fields.filter((f) => wanted.has(f.name));
    return { key, basic: members.filter((f) => !f.advanced), advanced: members.filter((f) => f.advanced) };
  });
}
