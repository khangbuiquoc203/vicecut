# ADR 0002: The composition root is split into a container and adapter factories

- Status: accepted (chosen by the project owner, 2026-11-21)

## Context

The project rules ask for both "only `bootstrap/container.py` constructs adapters" and "modules ≤ 250 lines".
The design has an Abstract Factory, `AdapterFactory` (real) and `DemoAdapterFactory` (simulated).
`container.py` was already 431 lines long, and the Studio milestones add dozens of adapters.

## Decision

- `bootstrap/container.py` only **assembles the object graph** (use cases, services, wiring). It does not call
  adapter constructors directly; it gets adapters from a factory.
- Adapters are constructed in `bootstrap/factories/`: `real.py` (which can be split by group: media, llm,
  youtube, tiktok, storage) and `demo.py`. Each module stays ≤ 250 lines.
- The rule becomes: "only `bootstrap/` (the container and the factories) constructs adapters". import-linter
  still stops domain and application from importing adapters.

## Consequences

- `vicecut serve --demo` only swaps the factory; the container does not change.
- One more level of indirection; factories contain object-creation code only, no logic.
