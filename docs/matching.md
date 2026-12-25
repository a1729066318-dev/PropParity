# Reading the evidence

1. Strip recognized locale markers from filenames and directories. Choose English, Chinese, an unmarked page, then other locales as the reference, in that order. Each other variant is paired once. Duplicate normalized locale markers make a group ambiguous. Language labels are path hints.
2. Read pipe tables and ignore common fenced examples. The first cell is the API name. Compare candidates by shared fields and section title, requiring a mutual best match with a margin.
3. Use the TypeScript compiler API to parse local file text. Resolve a limited subset of relative imports, interfaces, intersections, object spreads, `Pick` and `Omit`. Index declarations by file, directory and symbol. Relevant titles and field overlap contribute to the match. Near ties with conflicting evidence are marked ambiguous.
4. Report positive evidence with one-based line numbers. A one-sided field needs a declaration before it can generate an omission hint. Other sections can explain an apparent omission. When both translations share an unknown spelling, look for a unique similar unused field. Simple callback order is compared only when all three signatures have the same set of distinct named parameters.

## JSON fields

| Field | Interpretation |
| --- | --- |
| `summary.pairs` | Locale pairs identified from paths |
| `summary.comparable_pairs` | Pairs with a matched set of parameter tables |
| `summary.linked_pairs` | Pairs with at least one table linked to source |
| `summary.matched_fields` | Distinct source-backed keys per table pair, summed across all pairs |
| `pages[].paths` | Page A and B, with indices 0 and 1 |
| `tables[].doc_lines` | Header lines, ordered like the page paths |
| `tables[].declaration` | Entry symbol, declaration site and coverage. `partial` flags known gaps |
| `tables[].evidence` | A field-to-location map. Inherited members may live in a different file |
| `tables[].findings` | Each hint includes the source location. `check_side` identifies the page to review. Omissions point to a table header |
| `tables[].unverified` | Unresolved identifiers or findings deferred because section scopes differ |

Each `tables` array belongs to a page. Inspect `unpaired_tables`, `skipped_groups`,
`ignored`, `skipped_files` and `parse_errors` before interpreting an empty findings list.
Only detected gaps are reported. The scanner does not count every file excluded by policy.

## Boundaries

Input is UTF-8. The default size limit is 2 MiB per file. Hidden and common dependency,
test, build and generated paths are excluded. See [discovery](../src/propparity/crosscheck.py)
for the exact policy. The parser reads .ts, .tsx, .js, .jsx, .vue, .md and .mdx.
The implementation is a static approximation. Matching a declaration cannot establish
public API availability, supported versions, runtime behavior or translation quality.
