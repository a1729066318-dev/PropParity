"""Build a symbol index from text. Resolve local relative imports only."""

import json
import os
import posixpath
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path, PurePosixPath

from propparity.markdown_api import GENERIC, hyphen_to_camel, keys, slug

APP = Path(__file__).resolve().parent
EXT = (".ts", ".tsx", ".vue", ".js", ".jsx")
GEN = GENERIC | {
    "props",
    "type",
    "types",
    "interface",
    "interfaces",
    "prop",
    "dist",
    "lib",
    "es",
    "style",
    "styles",
}


def parse(files):
    if not files:
        return []
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Install Node.js 22.13+ or 24 to run the bundled parser.")
    cmd = [node, "--permission", "--allow-fs-read=" + str(APP), str(APP / "index_source.cjs")]
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "LANG", "LC_ALL"}
    }
    # Data travels only through standard input. Do not load tsconfig, project plugins or component code.
    result = subprocess.run(
        cmd,
        input="".join(json.dumps(t, ensure_ascii=False) + "\n" for t in files).encode("utf8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        cwd=APP,
        timeout=240,
    )
    if result.returncode:
        raise RuntimeError("TS parser failed. " + result.stderr.decode("utf8", "replace")[:300])
    docs = [json.loads(line) for line in result.stdout.splitlines() if line]
    if [d["path"] for d in docs] != [p for p, t in files]:
        raise RuntimeError("Incomplete parser output")
    return docs


def component_name(path):
    p = PurePosixPath(path)
    parts = [slug(v) for v in p.parts[:-1] if slug(v) not in GEN]
    return parts[-1] if parts else ""


def title_hint(t):
    s = re.sub(
        r"\b(?:api|configuration|props?|properties|options?|attributes?|type|parameters?|inputs?)\b",
        "",
        t["title"],
        flags=re.I,
    )
    # Component.Child denotes the child's API, even if it shares most parent fields.
    s = re.sub(r"^(?:[A-Za-z_]\w*\.)+([A-Za-z_]\w*)\b", r"\1", s.strip())
    s = re.sub(r"(?:props|options|attributes|parameters)$", "", slug(s))
    return s if len(s) > 1 else ""


def nested_component(table, component):
    """A generic props table can belong to a named WidgetChild or Widget.Child section."""
    trail = table.get("heading", ())
    if (
        not component
        or len(trail) < 2
        or not re.fullmatch(
            r"props?|properties|attributes?|options?|api|属性|参数|配置项", table["title"], re.I
        )
    ):
        return ""
    name = trail[-2]
    n = len(component)
    if name[:n].lower() == component and re.fullmatch(r"\.?[A-Z][A-Za-z0-9]*", name[n:]):
        return slug(name)
    return ""


def public_key(k, values, kind):
    if (
        k in values
        or not k.startswith(("data-", "aria-"))
        or kind not in {"defineProps", "vue-options"}
    ):
        return k
    alt = hyphen_to_camel(k)
    return alt if alt in values else k


def stem_key(n):
    return re.sub(
        r"(?:props|properties|attributes|options|params|proptypes)(?:type|interface)?$", "", slug(n)
    )


class Index:
    def __init__(self, asts):
        self.by_path = {r["path"]: r for r in asts}
        self.by_id = defaultdict(list)
        self.pool = defaultdict(list)
        self.cache = {}
        for src in asts:
            p = src["path"]
            stem = slug(PurePosixPath(p).stem)
            comp = component_name(p)
            for b in src["blocks"]:
                ref = (p, b["id"], b["line"], b["label"])
                self.by_id[(p, b["id"])].append(b)
                b.update(path=p, ref=ref, folder=comp, stem=stem, short=stem_key(b["id"]))
                for key in {comp, stem, b["short"], slug(b["id"]), b["short"].removeprefix("td")}:
                    if key and key not in GEN:
                        self.pool[key].append(b)

    def lookup(self, p, name):
        found = self.by_id.get((p, name))
        if found and len(found) == 1:
            return found[0]
        for alias, spec, symbol in self.by_path[p]["imports"]:
            if alias != name or not spec.startswith("."):
                continue
            x = posixpath.normpath(posixpath.join(posixpath.dirname(p), spec))
            if x.endswith(".js"):
                x = x[:-3]
            for path in [x] + [x + e for e in EXT] + [x + "/index" + e for e in EXT]:
                if path not in self.by_path:
                    continue
                target = symbol if symbol != "default" else self.by_path[path].get("def")
                items = self.by_id.get((path, target), [])
                if len(items) == 1:
                    return items[0]
        return None

    def resolve(self, b, trail=()):
        k = b["ref"]
        if k in trail or len(trail) > 9:
            return {}, True, frozenset()
        if k in self.cache:
            return self.cache[k]
        values = {}
        retired = {}
        partial = bool(b["skip"])
        marked = set(b.get("deprecated", ()))
        ordered = b.get("ordered", False)
        seen = set()
        cursor = 0

        def direct(end):
            nonlocal cursor
            # Runtime objects use the last assignment. Overloaded signatures
            # are retired only when every signature is tagged.
            for i in range(cursor, end):
                name, line = b["members"][i]
                values[name] = [b["path"], line]
                prior = not ordered and name in seen
                retired[name] = i in marked and (not prior or retired[name])
                seen.add(name)
            cursor = end

        for item in b["refs"]:
            direct(item.get("after", cursor))
            source = self.lookup(b["path"], item["name"]) if "name" in item else None
            if source is None:
                partial = True
                if ordered:
                    retired.clear()
                continue
            sub, err, deprecated = self.resolve(source, trail + (k,))
            partial |= err
            if err and ordered:
                retired.clear()
            for name, pos in sub.items():
                if item.get("op") and ((name in item["keys"]) != (item["op"] == "Pick")):
                    continue
                values[name] = pos
                retired[name] = name in deprecated and (ordered or retired.get(name, True))
        direct(len(b["members"]))
        self.cache[k] = values, partial, frozenset(key for key, old in retired.items() if old)
        return self.cache[k]

    def match(self, left, right, t, u):
        comp = left["component"]
        hints = {title_hint(t), title_hint(u)} - GEN - {""}
        child = nested_component(t, comp)
        if child != nested_component(u, comp):
            child = ""
        wanted = keys(t) | keys(u)
        candidates = {}
        for q in hints | {comp, child}:
            for b in self.pool.get(q, []):
                candidates[b["ref"]] = b
        scored = []
        for b in candidates.values():
            ident = slug(b["id"])
            suffix = b["short"]
            relative = b["folder"] == comp or b["stem"] == comp
            exact = bool(comp and suffix in {comp, "td" + comp, "i" + comp})
            titled = bool(hints & {ident, suffix, suffix.removeprefix("td")})
            if child and suffix == child and (relative or child in {b["folder"], b["stem"]}):
                titled = True
            kind = b["label"]
            prop = bool(
                re.search(
                    r"(props|propTypes|properties|attributes|options|params)(?:type|interface)?$",
                    b["id"],
                    re.I,
                )
            ) or kind in {"props-file", "propTypes", "vue-options", "defineProps"}
            # A nested subcomponent is not its parent's public props declaration.
            if (
                kind in {"defineProps", "vue-options"}
                and b["stem"] not in {comp, "index", "main", "component"} | hints
                and not titled
            ):
                continue
            # Unqualified documents use the unqualified entry point if both exist.
            neutral = re.sub(
                r"\.(?:native|web|ios|android|taro|mini|mobile|h5)\.(?=[^.]+$)",
                ".",
                b["path"],
                flags=re.I,
            )
            if neutral != b["path"] and neutral in self.by_path:
                continue
            if not (relative or exact or titled):
                continue
            if not (prop or exact or titled):
                continue
            values, partial, _ = self.resolve(b)
            names = {public_key(k, values, kind) for k in wanted}
            hit = len(names & values.keys())
            coverage = hit / max(1, len(names))
            if not hit or (hit < 2 and len(names) > 2) or coverage < 0.28:
                continue
            if hit == 1 and not (exact or titled or relative and prop):
                continue
            # Distant copies with the same name must win on evidence, never on lexical order.
            same = 0
            for x, y in zip(left["path"].split("/")[:-1], b["path"].split("/")[:-1]):
                if x != y:
                    break
                same += 1
            score = (
                43 * coverage
                + min(hit, 8) * 1.5
                + int(relative) * 15
                + int(exact) * 17
                + int(titled) * 28
                + int(prop) * 8
                + min(same, 6) * 4
                - int(partial) * 2
            )
            if score < 42:
                continue
            scored.append((score, b, values, partial, hit, len(names)))
        if child:
            scoped = [x for x in scored if x[1]["short"] == child]
            scored = scoped or scored
        if not scored:
            return "unresolved", None, {}, frozenset()
        # Prefer the typed declaration over matching run-time propTypes for the same component.
        # Do not pick between unrelated declarations with equal evidence.
        typed = {}
        for _, item, _, _, nh, _ in scored:
            if item["label"] in {"type", "interface"}:
                k = (str(PurePosixPath(item["path"]).parent), item["id"])
                typed[k] = max(typed.get(k, 0), nh)
        scored = [
            x
            for x in scored
            if x[1]["label"] != "propTypes"
            or typed.get((str(PurePosixPath(x[1]["path"]).parent), x[1]["id"]), -1) < x[4]
        ]
        scored.sort(key=lambda x: (-x[0], x[1]["ref"]))
        s, b, values, partial, hits, recognized = scored[0]
        for s2, _, other, _, _, _ in scored[1:]:
            if s - s2 >= 6:
                break
            if values != other:
                # A derived props interface can add properties while inheriting every
                # other field at the very same declaration sites. Keep the superset.
                if len(values) > len(other) and all(values.get(k) == v for k, v in other.items()):
                    continue
                return "ambiguous", None, {}, frozenset()
        return (
            "matched",
            {
                "file": b["path"],
                "name": b["id"],
                "line": b["line"],
                "kind": b["label"],
                "partial": partial,
                "hit": hits,
                "recognized": recognized,
                "declared": len(values),
            },
            values,
            self.cache[b["ref"]][2],
        )
