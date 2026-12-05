## Summary

-

## Test plan

- [ ] Python, if touched (in `python/`): `ruff check .`, `ruff format --check .`, `mypy`, `lint-imports`, and `pytest` pass
- [ ] Rust, if touched (in `rust/`): `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`, and `cargo deny check` pass
- [ ] Frontend, if touched: `typecheck`, `lint`, `depcruise`, `test`, and `build` pass
- [ ] New UI has a Storybook story in light and dark, with no serious accessibility violation
- [ ] API changed? `vicecut openapi` and `npm run gen:api` were re-run
- [ ] Web UI text is English and in `en.json`; clip content stays Vietnamese
- [ ] No secrets, no telemetry, no captcha or fingerprint evasion

## Notes

-
