## Summary

-

## Test plan

- [ ] `ruff check .`, `ruff format --check .`, `mypy`, `lint-imports`, and `pytest` pass
- [ ] Frontend, if touched: `typecheck`, `lint`, `depcruise`, `test`, and `build` pass
- [ ] New UI has a Storybook story in light and dark, with no serious accessibility violation
- [ ] API changed? `vicecut openapi` and `npm run gen:api` were re-run
- [ ] Web UI text is English and in `en.json`; clip content stays Vietnamese
- [ ] No secrets, no telemetry, no captcha or fingerprint evasion

## Notes

-
