import { isClipTab, type ClipTab } from "./status";

/** The tab named in the URL (``/clips?tab=published``); the review tab when there is none. */
export function clipTab(search: { tab?: unknown }): ClipTab {
  return isClipTab(search.tab) ? search.tab : "pending";
}

/** The clip after ``current`` in its tab. Once a decision takes ``current`` out of the tab, the
 * first one left is next (the list is newest first, the way the user works down it). */
export function nextClipId(ids: readonly string[], current: string): string | null {
  const at = ids.indexOf(current);
  if (at === -1) return ids[0] ?? null;
  return ids[at + 1] ?? null;
}

/** The moment on YouTube the clip was cut from; only for a real YouTube video id. */
export function sourceUrl(videoId: string, startS: number | null): string | null {
  if (!/^[\w-]{11}$/.test(videoId)) return null;
  const at = startS && startS > 0 ? `&t=${Math.floor(startS)}s` : "";
  return `https://www.youtube.com/watch?v=${videoId}${at}`;
}

export type ClipView = "grid" | "table";

/** How the library shows clips, from the URL (``?view=table``); stills in a grid by default. */
export function clipView(search: { view?: unknown }): ClipView {
  return search.view === "table" ? "table" : "grid";
}
