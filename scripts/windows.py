import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


from propparity.cli import display_rows  # noqa: E402
from propparity.crosscheck import scan  # noqa: E402
from propparity.delta import findings, locations  # noqa: E402

CAPTIONS = {
    "default-value": "默认值与源码中的字面量不同",
    "type-shape": "类型与源码中的声明不同",
    "shared-spelling-hint": "两份表与源码的写法可能不同",
    "different-name": "两份表的名字不同",
    "repeated-name": "一处可能被重复项覆盖",
    "callback-order": "回调参数顺序不同",
    "possible-omission": "另一张表可能缺少字段",
}


def present(result):
    s = result["summary"]
    print(
        f"\n找到 {s['pairs']} 对文档，其中 {s['comparable_pairs']} 对可以比表，{s['linked_pairs']} 对定位到源码。"
    )
    print(
        f"已定位 {s['linked_tables']} 对表，{s['ambiguous_tables']} 对有多个候选，{s['unresolved_tables']} 对无可靠声明。"
    )
    if s["parse_errors"] or s["skipped_files"]:
        print(f"源码解析异常 {s['parse_errors']} 个文件，跳过 {s['skipped_files']} 个文件。")
    if not s["linked_tables"]:
        print("没有匹配到可检查的声明。请确认这个目录包含源码和至少两种语言的 Markdown 参数表。")
        return 2
    print("以下为复查线索，运行过程中没有修改文件。")
    raw_rows = list(findings(result))
    rows = list(display_rows(raw_rows))
    if len(rows) < len(raw_rows):
        print(f"共 {len(raw_rows)} 条提示，合并重复项后显示 {len(rows)} 条。")
    single_doc_kinds = {"default-value", "type-shape", "callback-order"}
    for kind, caption in CAPTIONS.items():
        group = [row for row in rows if row[2]["kind"] == kind]
        if not group:
            continue
        print("\n◆", caption)
        for page, table, item in group:
            print("\n ", item["field"], end="")
            if kind in single_doc_kinds:
                if kind == "callback-order":
                    print("  文档", item["observed"], "  声明", item["expected"])
                else:
                    print("  文档", item["observed"], "  源码", item["expected"])
                for path, ln in locations(page, table, item):
                    loc = path if ln is None else path + "#L" + str(ln)
                    print("    文档", loc)
            else:
                if kind == "possible-omission":
                    print("  待看第", item["check_side"] + 1, "份文档，定位到表头")
                else:
                    print("  待核对", item["observed"])
                if kind == "shared-spelling-hint":
                    locs = locations(page, table, item)
                else:
                    lines = list(table["doc_lines"])
                    if "lines" in item:
                        lines = list(item["lines"])
                    else:
                        if "side" in item:
                            lines[item["side"]] = item["doc_line"]
                        if "check_line" in item:
                            lines[item["check_side"]] = item["check_line"]
                    locs = list(zip(page["paths"], lines))
                for j, (path, ln) in enumerate(locs, 1):
                    if ln is not None:
                        print("   ", j, path + "#L" + str(ln))
            print("    源码", item["source"][0] + "#L" + str(item["source"][1]))
    if not s["pairs_with_findings"]:
        print("已匹配的范围内没有触发提示。未匹配的表仍需检查。")
    print("\n详细结果可通过 propparity 的 --json 选项查看。")
    return 0


def main():
    name = (sys.argv[1] if len(sys.argv) > 1 else "").strip().strip('"')
    if not name:
        name = input("粘贴本地仓库根目录，直接回车运行自带示例\n> ").strip().strip('"')
    if not name:
        name = str(Path(__file__).resolve().parents[1] / "examples")
    try:
        print("正在本地读取文件…")
        return present(scan(name))
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print("无法完成扫描，请核对目录和 Node.js 环境。", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
