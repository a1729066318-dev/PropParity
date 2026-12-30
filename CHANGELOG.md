# Changelog

## 0.7.0 — 2026-12-30

- Show the previous and current locations when one field changes finding
  kind in a matched section. The Action summary previews up to three
  changes. Use `--verbose` to see all of them.
- Group duplicate checks in the Windows reader and point to the specific
  page for default, type and callback differences.
- Check literal Vue `<script setup>` defaults for supported local types.
  [Try a three-language example](docs/vue.md) without installing the package.
- Show identical default, type and callback evidence once across locales.
  JSON and the seven Action outputs keep counting individual paired findings.
- Improve matching of nested component sections. Keep suspected deprecated
  targets and recognized API role differences in `unverified` for review.
- Warn about missing sparse checkout inputs in the Action, including nested
  checkouts. In strict mode these omissions now cause exit 2. The default
  advisory policy still reports them without failing the step.
- Explain when a new or dropped finding has no comparable page pair and
  declaration in the other revision. Include up to three affected base page
  pairs in the Action summary.
- Add `newly_linked` and `no_longer_linked` to CLI JSON comparisons.
  The CLI exit policies are unchanged.
- Add [two local replays](docs/coverage.md) and an advisory workflow example.

## 0.6.0 — 2026-12-27

- Compare a working tree or two local Git commits with `--base-sha` and optional `--head-sha`. Run `scripts/check.py` from the source archive without installing the package.
- Match repeated findings by stable section evidence. This keeps a repair in one table from hiding the same regression in another distinguishable table.
- Read simple boolean and decimal defaults in combined type columns. Recognize bare API names after a bold `Required` badge.
- Separate parse failures and skipped files in Action summaries. Show a bounded sample of paths for each revision.
- Bound raw Git responses in comparison mode and avoid large synchronous input writes to Git on Windows.
- Publish [replay instructions](docs/pilot.md) and machine-readable results for fixed revisions.

## 0.5.0 — 2026-12-26

- Add a read-only composite GitHub Action with file annotations, job summaries and seven outputs.
- Compare a checkout against a local base commit. Ignore line shifts and count repeated findings individually.
- Keep existing findings out of optional PR gates. Report lost table coverage separately.
- Share file inclusion and annotation rules with the CLI. CLI flags and exit codes are unchanged.

## 0.4.0 — 2026-12-25

- Compare literal defaults from Vue prop options and typed React destructuring with each documented language.
- Flag single values documented as arrays, arrays documented as single values and primitive types documented in place of Record mappings.
- Show source lines and per-cell coverage. Keep the existing conflict threshold.
- Suppress spelling suggestions for matching kebab-case data and ARIA attributes.

## 0.3.0 — 2026-12-25

- Package the offline scanner as a Python wheel and source distribution with a console command.
- Add GitHub Actions annotations, an optional conflict-only exit policy and a Windows launcher.
- Test CLI behavior, installation, UTF-8 output and paths with spaces. Retain the original matching rules.

## 0.2.3 — Research prototype

- Pair Markdown API tables across locales and resolve field locations in JS, TS and Vue projects.
- Check name differences, repeated replacements, plausible omissions, common typos and simple callback argument order.
- Account for escaped required-field markers.
