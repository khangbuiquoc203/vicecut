import type { ReactNode } from "react";

/** A whole page that could not be shown (not found, crashed): the brand mark, what happened in
 * words, and the way out. */
export function ProblemState({ title, body, detail, actions }: { title: string; body: string; detail?: string; actions: ReactNode }) {
  return (
    <section className="mx-auto flex max-w-lg flex-col items-center gap-4 py-16 text-center">
      <img src="/brand-mark.png" alt="" width={64} height={64} className="h-16 w-16" />
      <h1 className="font-serif text-display font-medium">{title}</h1>
      <p className="text-body text-text-secondary">{body}</p>
      {detail ? <p className="max-w-full break-words rounded-md bg-surface-muted px-3 py-2 font-mono text-meta text-text-secondary">{detail}</p> : null}
      <div className="flex flex-wrap justify-center gap-3">{actions}</div>
    </section>
  );
}
