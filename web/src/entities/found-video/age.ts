/** How long ago a video went up, in whole hours or (from two days) whole days. */
export function videoAge(publishedAt: string, now: number): { hours: number } | { days: number } {
  const published = new Date(publishedAt).getTime();
  const hours = Number.isNaN(published) ? 0 : Math.max(0, Math.floor((now - published) / 3_600_000));
  return hours < 48 ? { hours } : { days: Math.floor(hours / 24) };
}

/** A video's length as h:mm:ss (or m:ss under an hour). */
export function videoLength(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const rest = String(whole % 60).padStart(2, "0");
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}
