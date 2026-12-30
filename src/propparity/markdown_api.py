"""Pair localized Markdown paths and keep separate sections and original line numbers."""

import re
from collections import defaultdict

from propparity.check_docs import _visible, cells, clean
from propparity.combined_default import split_combined_cell
from propparity.literal_values import normalize_literal

LOCALE = r"en(?:[-_]?us|[-_]?gb)?|zh(?:[-_]?cn|[-_]?tw|[-_]?hans|[-_]?hant|[-_]?hk)?|cn|ja(?:[-_]?jp)?|ko(?:[-_]?kr)?|fr(?:[-_]?fr)?|es(?:[-_]?es)?|de(?:[-_]?de)?|pt[-_]?br|ru(?:[-_]?ru)?"
LOCALE_RE = re.compile("^(?:" + LOCALE + ")$", re.I)
TOKEN = re.compile(r"(?:^|[._-])(" + LOCALE + r")$", re.I)
PREFIX = re.compile("^(" + LOCALE + r")[._-]", re.I)
GENERIC = set(
    "doc docs documentation components component packages web api examples example demo demos guide src main index readme demoentry indexdemoentry indexdemo props properties attributes usage overview basic intro reference common pages md markdown en cn zh enus zhcn".split()
)
TYPES = set(
    "type types datatype 类型 属性类型 参数类型 数据类型 型 タイプ tipo typ 유형 타입 тип".split()
)
DEFAULTS = set(
    "default defaults defaultvalue defaultvalues 默认 默认值 缺省值 默認值 只读值 初期値 デフォルト デフォルト値 기본값 défaut pardéfaut valeurpardéfaut standard predeterminado padrão".split()
)
FIELDS = set(
    "name property properties prop props propname parameter param attribute attributes option field 参数 属性 属性名 参数名 名称 字段 参数名称 配置 配置项 属性名称 参數 屬性 属性名 名前 プロパティ パラメータ 이름 속성 nom nomdepropriété attribut nombre propiedad nome свойство".split()
)
IGNORE_HEAD = re.compile(
    r"\b(events?|methods?|slots?|css variables?|styles?|emits?|callbacks?|animations?|theme tokens?)\s*$|事件$|方法$|插槽$|样式变量$|イベント$|スロット$",
    re.I,
)
CELL_FIELDS = FIELDS | {"parameters", "key", "键名", "method"}


def slug(s):
    return re.sub("[^a-z0-9]", "", s.lower())


def hyphen_to_camel(s):
    return re.sub(r"-([a-z])", lambda v: v[1].upper(), s)


def camel(s):
    if s.startswith(("data-", "aria-")):
        return s
    return hyphen_to_camel(s)


def norm_lang(lang):
    t = slug(lang)
    if t in {"zh", "cn", "zhcn", "zhhans"}:
        return "zh"
    if t in {"zhtw", "zhhant", "zhhk"}:
        return "zh-Hant"
    return t[:2]


def identity(path):
    items = path.split("/")
    dirs = []
    lang = None
    for part in items[:-1]:
        if LOCALE_RE.match(part):
            lang = norm_lang(part)
        else:
            dirs.append(part)
    leaf = items[-1].rsplit(".", 1)[0]
    m = TOKEN.search(leaf)
    if m:
        lang = norm_lang(m[1])
        leaf = leaf[: m.start()]
    elif m := PREFIX.match(leaf):
        lang = norm_lang(m[1])
        leaf = leaf[m.end() :]
    stub = leaf or "index"
    if stub.lower() == "readme":
        stub = "index"
    parts = dirs + [stub]
    component = next((slug(v) for v in reversed(parts) if slug(v) not in GENERIC and slug(v)), "")
    return "/".join(parts).lower(), lang, component


def groups(paths):
    pool = defaultdict(list)
    for p in paths:
        key, lang, component = identity(p)
        pool[key].append({"lang": lang or "base", "path": p, "component": component})
    out = []
    skips = []
    for key, entries in sorted(pool.items()):
        if not any(e["lang"] != "base" for e in entries):
            continue
        if len(entries) < 2 or len({e["lang"] for e in entries}) != len(entries):
            skips.append(
                {
                    "group": key,
                    "reason": "unpaired" if len(entries) < 2 else "ambiguous-locale",
                    "files": [e["path"] for e in entries],
                }
            )
            continue
        entries.sort(key=lambda x: ({"en": 0, "zh": 1, "base": 2}.get(x["lang"], 3), x["lang"]))
        for e in entries[1:]:
            out.append((entries[0], e))
    return out, skips


def field(s):
    # Only unwrap a bold Required badge followed by a single bare field name.
    if badge := re.fullmatch(r"\*\*Required\*\*[ \t]+([A-Za-z_$][A-Za-z0-9_$-]*)", s):
        s = badge[1]
    s = re.sub(r"\s*\\\*\s*$", "", s)
    t = clean(re.sub(r"<[^>]*>", "", s).strip())
    t = re.sub(
        r"\s*(?:\((?:v-model|optional|required|[?])\)|\*+|[?])\s*$", "", t, flags=re.I
    ).strip(" \x60")
    # Angular inputs and Vue model notation are kept visible, with a separate lookup key.
    name = t[1:-1] if re.fullmatch(r"\[[a-zA-Z_][\w-]*\]", t) else t
    if name.startswith("v-model:"):
        name = name[8:]
    if not re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$:-]*", name) or name == "_":
        return None
    return t, camel(name)


_COMBINED_HEADER = re.compile(
    r"(?:Type|类型|型)[ \t\u00a0\u3000]*(`?)"
    r"(?:\((?:Default|默认值|初期値)\)|（(?:Default|默认值|初期値)）)\1",
    re.I,
)


def tables(text):
    lines = list(_visible(text))
    result = []
    heads = {}
    active = None
    for i, line in enumerate(lines):
        heading = re.match(r"^\s*(#{1,6})\s+(.+)", line)
        if heading:
            lv = len(heading[1])
            heads = {k: v for k, v in heads.items() if k < lv}
            component = re.fullmatch(
                r"\x60?<([A-Z][\w.]*)\s*/?>\x60?(?:\s+(?i:props?|api|attributes|属性|参数))?",
                heading[2].strip(),
            )
            heads[lv] = (
                component[1]
                if component
                else re.sub(r"<[^>]*>|\{#[^}]*\}", "", heading[2]).strip(" #*:\x60")
            )
            active = None
            continue
        row = cells(line)
        if len(row) < 2:
            active = None
            continue
        bar = cells(lines[i + 1]) if i + 1 < len(lines) else []
        if len(row) == len(bar) and all(re.fullmatch(r":?-+:?", v.replace(" ", "")) for v in bar):
            active = None
            title = next(reversed(heads.values()), "")
            tags = [re.sub(r"[\s*_:\x60]", "", v.lower()) for v in row]
            tags = [
                re.sub(r"^(type|类型|型)[(（](?:default|默认值|初期値)[)）]$", r"\1", v)
                for v in tags
            ]
            if IGNORE_HEAD.search(title):
                continue
            has_type = bool(TYPES.intersection(tags))
            has_default = bool(DEFAULTS.intersection(tags))
            if not (has_type and has_default or tags[0] in FIELDS and (has_type or has_default)):
                continue
            type_col = next((j for j, v in enumerate(tags) if v in TYPES), None)
            default_cols = [j for j, v in enumerate(tags) if v in DEFAULTS - {"只读值"}]
            default_col = default_cols[0] if len(default_cols) == 1 else None
            width = len(tags)
            named_field = tags[0] in CELL_FIELDS
            simple_type = sum(v in TYPES for v in tags) == 1
            combined_default = (
                not has_default
                and simple_type
                and type_col is not None
                and _COMBINED_HEADER.fullmatch(row[type_col])
            )
            active = {
                "title": title,
                "heading": list(heads.values())[-3:],
                "line": i + 1,
                "rows": [],
                "ignored": [],
            }
            result.append(active)
            continue
        if not active or all(re.fullmatch(r":?-+:?", s.replace(" ", "")) for s in row):
            continue
        f = field(row[0])
        if f:
            aligned = named_field and len(row) == width
            cell_type = row[type_col] if aligned and type_col and simple_type else None
            literal = normalize_literal(row[default_col]) if aligned and default_col else None
            if combined_default and cell_type:
                if scalar := split_combined_cell(cell_type):
                    cell_type, value = scalar
                    literal = normalize_literal(value)
            active["rows"].append(
                {
                    "raw": f[0],
                    "key": f[1],
                    "line": i + 1,
                    "literal": literal,
                    "type": cell_type,
                    "parameters": named_parameters(cell_type) if cell_type else [],
                }
            )
        else:
            active["ignored"].append(i + 1)
    return result


def keys(t):
    return {r["key"] for r in t["rows"]}


def named_parameters(value):
    value = value.replace("&gt;", ">").replace("\x60", "").strip()
    m = re.fullmatch(r"\(([^()]+)\)\s*=>\s*[^()]+", value)
    if not m:
        return []
    names = []
    for part in m[1].split(","):
        n = re.fullmatch(r"\s*([A-Za-z_$][\w$]*)\??\s*:\s*[^:,{}]+\s*", part)
        if not n:
            return []
        names.append(n[1])
    return names if len(set(names)) == len(names) > 1 else []


def similarity(a, b):
    x, y = keys(a), keys(b)
    if not x or not y:
        return -1
    name = slug(a["title"])
    tag = 0.45 if name and name == slug(b["title"]) else 0
    return 2 * len(x & y) / (len(x) + len(y)) + tag


def pair_tables(left, right):
    # A mutual best match is safer than aligning by row/table number.
    hits = []
    used = set()
    for i, x in enumerate(left):
        ls = sorted(((similarity(x, y), j) for j, y in enumerate(right)), reverse=True)
        if not ls:
            continue
        v, j = ls[0]
        if v < 0.34 and (v < 0 or len(left) != 1 or len(right) != 1):
            continue
        if len(ls) > 1 and v - ls[1][0] < 0.06:
            continue
        back = sorted(((similarity(t, right[j]), z) for z, t in enumerate(left)), reverse=True)
        if back[0][1] != i or (len(back) > 1 and v - back[1][0] < 0.06):
            continue
        hits.append((x, right[j]))
        used.update([(0, i), (1, j)])
    unmatched = [
        {"side": side, "line": t["line"], "title": t["title"]}
        for side, items in enumerate([left, right])
        for i, t in enumerate(items)
        if (side, i) not in used
    ]
    return hits, unmatched
