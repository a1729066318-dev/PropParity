window.PPProof = {
  "repo": "rsuite/rsuite",
  "pr": 5125,
  "base": "cbfaa363d85963f192c6d9d1432f959c916bc4e8",
  "head": "746c8a5750424262c0a17e56a9809b82a585d32f",
  "tool": {
    "name": "PropParity",
    "version": "0.7.0",
    "zip": "PropParity-0.7.0-source.zip",
    "sha256": "1bd96b4a50afb9adc99315112e1cc36c0b7047283cabe45060d7a68818e8f598",
    "url": "https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/PropParity-0.7.0-source.zip"
  },
  "field": "onToggle",
  "scope": "repository",
  "files": {
    "source": {
      "path": "src/Button/Button.tsx",
      "line": 63,
      "order": [
        "active",
        "event"
      ]
    },
    "en": {
      "path": "docs/pages/components/button/en-US/index.md",
      "line": 108,
      "order": [
        "active",
        "event"
      ]
    },
    "zh": {
      "path": "docs/pages/components/button/zh-CN/index.md",
      "line": 102,
      "order": [
        "event",
        "active"
      ],
      "after": [
        "active",
        "event"
      ]
    }
  },
  "forward": {
    "new": 0,
    "existing": 6,
    "dropped": 1,
    "newly_linked": 0,
    "no_longer_linked": 0,
    "summary": {
      "document_files": 1204,
      "source_files": 1531,
      "skipped_files": 0,
      "pairs": 149,
      "unpaired_groups": 0,
      "comparable_pairs": 94,
      "linked_pairs": 76,
      "paired_tables": 178,
      "linked_tables": 116,
      "ambiguous_tables": 1,
      "unresolved_tables": 61,
      "matched_fields": 900,
      "default_checks": 7,
      "type_checks": 658,
      "parse_errors": 0,
      "deferred_hints": {
        "deprecated-target": 1
      },
      "pairs_with_findings": 0,
      "finding_types": {}
    },
    "hints": []
  },
  "reverse": {
    "new": 1,
    "existing": 6,
    "dropped": 0,
    "newly_linked": 0,
    "no_longer_linked": 0,
    "summary": {
      "document_files": 1204,
      "source_files": 1531,
      "skipped_files": 0,
      "pairs": 149,
      "unpaired_groups": 0,
      "comparable_pairs": 94,
      "linked_pairs": 76,
      "paired_tables": 178,
      "linked_tables": 116,
      "ambiguous_tables": 1,
      "unresolved_tables": 61,
      "matched_fields": 900,
      "default_checks": 7,
      "type_checks": 658,
      "parse_errors": 0,
      "deferred_hints": {
        "deprecated-target": 1
      },
      "pairs_with_findings": 1,
      "finding_types": {
        "callback-order": 1
      }
    },
    "hints": [
      {
        "kind": "callback-order",
        "field": "onToggle",
        "path": "docs/pages/components/button/zh-CN/index.md",
        "line": 102,
        "observed": [
          "event",
          "active"
        ],
        "expected": [
          "active",
          "event"
        ],
        "source": [
          "src/Button/Button.tsx",
          63
        ],
        "other": [
          "active",
          "event"
        ]
      }
    ]
  }
};
