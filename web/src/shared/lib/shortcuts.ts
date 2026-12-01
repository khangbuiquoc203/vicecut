const TYPING = ["INPUT", "TEXTAREA", "SELECT"];

/** A one-key shortcut (A, R, E…) fires only when nothing else wants the key: no Ctrl, Cmd or Alt
 * (Ctrl+R reloads the page, Ctrl+A selects all), not a held-down repeat, not while typing, and
 * not while a dialog is open. */
export function isPlainShortcut(event: KeyboardEvent): boolean {
  if (event.ctrlKey || event.metaKey || event.altKey || event.repeat || event.defaultPrevented) return false;
  const target = event.target;
  if (target instanceof HTMLElement && (TYPING.includes(target.tagName) || target.closest("[contenteditable='true']"))) {
    return false;
  }
  return document.querySelector("[role='dialog']") === null;
}
