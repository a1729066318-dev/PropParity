# Running in CI

Run at the repository root. Use Python 3.10+ and Node.js 22.13+ on PATH.
Install a reviewed wheel from your own build artifacts. This example assumes the
file is in `tools`. Adjust that path to your project.

```yaml
- name: Install the local wheel
  run: python -m pip install --no-index ./tools/propparity-0.4.0-py3-none-any.whl
- name: Review localized API references
  run: propparity . --github
```

`--github` emits file annotations for [GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands).
Shared spelling hints annotate both localized pages. Possible omissions link to
the table header on the side to check. One hint may produce two annotations.

With the default policy, review hints leave the command successful. Missing
coverage and command errors return 2. Use `--fail-on-conflicts` after reviewing
your baseline. Use `--fail-on-findings` if all review hints warrant a failing job.
Export JSON in a separate invocation for evidence and coverage trends.

Use a normal pull-request event and read-only repository permissions. The
[example workflow](github-actions.yml) tests and builds the scanner. It is supplied as an inactive example.
It does not publish packages, create commits or post review comments.
