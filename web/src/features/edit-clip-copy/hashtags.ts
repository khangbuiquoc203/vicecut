/** Hashtags as typed in one text field: separated by spaces or commas, '#' optional. */
export function parseHashtags(text: string): string[] {
  const seen = new Set<string>();
  const tags: string[] = [];
  for (const raw of text.split(/[\s,]+/)) {
    const body = raw.replace(/^#+/, "");
    if (body && !seen.has(body.toLowerCase())) {
      seen.add(body.toLowerCase());
      tags.push(`#${body}`);
    }
  }
  return tags;
}

export function formatHashtags(tags: readonly string[]): string {
  return tags.map((tag) => (tag.startsWith("#") ? tag : `#${tag}`)).join(" ");
}
