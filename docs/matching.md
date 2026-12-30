# Reading the evidence

1. Strip recognized locale markers from filenames and directories. Choose English, Chinese, an unmarked page, then other locales as the reference, in that order. Each other variant is paired once. Duplicate normalized locale markers make a group ambiguous. Language labels are path hints.
2. Read pipe tables and ignore common fenced examples. The first cell is the API name. A leading `**Required**` badge followed by horizontal space and a single bare field name is recognized. Compare candidates by shared fields and section title, requiring a mutual best match with a margin.
3. Use the TypeScript compiler API to parse local file text. Resolve a limited subset of relative imports, interfaces, intersections, object spreads, `Pick` and `Omit`. Index declarations by file, directory and symbol. Relevant titles and field overlap contribute to the match. Near ties with conflicting evidence are marked ambiguous.
4. Report positive evidence with one-based line numbers. A one-sided field needs a declaration before it can generate an omission hint. Other sections can explain an apparent omission. When both translations share an unknown spelling, look for a unique similar unused field. Simple callback order is compared only when all three signatures have the same set of distinct named parameters.

## JSON fields

| Field | Interpretation |
| --- | --- |
| `summary.pairs` | Locale pairs identified from paths |
| `summary.comparable_pairs` | Pairs with a matched set of parameter tables |
| `summary.linked_pairs` | Pairs with at least one table linked to source |
| `summary.matched_fields` | Distinct source-backed keys per table pair, summed across all pairs |
| `summary.default_checks` | Document cells with a comparable literal and a unique source default |
| `summary.type_checks` | Document cells compared under the supported type rules |
| `pages[].paths` | Page A and B, with indices 0 and 1 |
| `tables[].doc_lines` | Header lines, ordered like the page paths |
| `tables[].declaration` | Entry symbol, declaration site and coverage. `partial` flags known gaps |
| `tables[].evidence` | A field-to-location map. Inherited members may live in a different file |
| `tables[].findings` | Each hint includes the source location. `check_side` identifies the page to review. Omissions point to a table header |
| `tables[].unverified` | Unresolved identifiers or findings deferred because section scopes differ |

Each `tables` array belongs to a page. Inspect `unpaired_tables`, `skipped_groups`,
`ignored`, `skipped_files` and `parse_errors` before interpreting an empty findings list.
Only detected gaps are reported. The scanner does not count every file excluded by policy.

## Cell checks

These checks run on the linked rows of paired tables. They count individual
cells, so a problem shared by two translations yields two notices. Each notice
has `check_side`, `check_line`, `observed`, `expected` and a `source` path and
line. A page participating in several language pairs can be counted more than
once. A zero count means that the check had no comparable cells.

- `default-value` reads a dedicated default column. Supported literals are
  lowercase booleans and plain decimal numbers, optionally in a single code
  span. For example, `0.50` compares equal to `0.5`. Strings, units, computed
  expressions, implicit defaults and placeholder dashes are skipped.
  If there is no default column, a single `Type (Default)`, `类型（默认值）`
  or `型 (初期値)` header can declare a combined column. For example,
  `boolean (false)` and `number (0.50)` split into a type and a default. A
  code span around the type or the entire parenthesized suffix is allowed.
  A space or tab between them is required. Type and value must agree.
  This rule skips units, complex types, multiple type columns and broken rows.
  Sources include explicit Vue Number and Boolean prop options and named
  React components with an identifiable props type. Destructuring must be
  in the first parameter or the first constant declaration in the function.
  React bindings are skipped for modules containing a `defaultProps` identifier
  or string. Check whether a wrapper, service or theme overrides the value.
- `type-shape` compares simple TypeScript property signatures. It flags a
  named type versus an array of that same type or a primitive versus a
  simple Record mapping, including Partial or Readonly around the Record.
  A union, a link to a named type or an unrelated alias needs manual review.

Repeated fields or cells in rows with unexpected widths are skipped. These
are GitHub notices. Only `--fail-on-findings` treats them as failures.

### Vue setup defaults

For `<script setup lang="ts">` the scanner looks for one top-level
`withDefaults(defineProps<Props>(), { ... })` expression or a simple constant
binding. It supports unambiguous local interfaces and selected local type
aliases, including `Partial<{ ... }>`. A numeric literal for `string | number`
also requires that exact two-member union in the document type cell, in
either order. A quoted number is a string. Imported types, overlapping
macros such as `defineModel`, spreads and computed defaults can prevent a
check. [Run the example](vue.md) to see how shared rows are displayed.

### Suggestions held for review

`tables[].unverified` keeps evidence that needs a human decision.
`deprecated-target` means the suggested destination has a resolved
`@deprecated` tag. `distinct-api-roles` marks a narrow case where a Vue slot
or inherited callback has separate source evidence from the similarly named
property. Its `role_source` gives the second location. These records are
excluded from failure policies. A matching exact field can still yield a
default or type notice.

## Boundaries

Input is UTF-8. The default size limit is 2 MiB per file. Hidden and common dependency,
test, build and generated paths are excluded. See [discovery](../src/propparity/crosscheck.py)
for the exact policy. The parser reads .ts, .tsx, .js, .jsx, .vue, .md and .mdx.
The implementation is a static approximation. Matching a declaration cannot establish
public API availability, supported versions, runtime behavior or translation quality.
