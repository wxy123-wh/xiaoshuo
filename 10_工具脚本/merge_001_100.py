from __future__ import annotations

import csv
from collections import OrderedDict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BASE_PREFIX = "第001-010章"
OUT_PREFIX = "第001-100章"
RANGES = ["011-028", "029-046", "047-064", "065-082", "083-100"]
FUNCTIONS = ["场景推进", "动作描写", "语言描写", "神态描写", "环境描写", "心理认知", "设定信息", "人物物件", "其他"]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def format_pct(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def format_avg(value: float) -> str:
    return f"{value:.1f}"


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "|" + "|".join(headers) + "|",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in rows:
        lines.append("|" + "|".join(row) + "|")
    return "\n".join(lines)


def collect_rows() -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    chapter_rows = read_csv(ROOT / f"{BASE_PREFIX}_章节总览.csv")
    function_rows = read_csv(ROOT / f"{BASE_PREFIX}_功能分类.csv")
    scene_rows = read_csv(ROOT / f"{BASE_PREFIX}_场景段落.csv")

    for section in RANGES:
        base = ROOT / "agent_outputs" / section
        missing = [name for name in ["章节总览.csv", "功能分类.csv", "场景段落.csv"] if not (base / name).exists()]
        if missing:
            raise FileNotFoundError(f"{section} 缺少文件：{', '.join(missing)}")
        chapter_rows.extend(read_csv(base / "章节总览.csv"))
        function_rows.extend(read_csv(base / "功能分类.csv"))
        scene_rows.extend(read_csv(base / "场景段落.csv"))

    chapter_rows.sort(key=lambda row: row["章号"])
    function_rows.sort(key=lambda row: (row["章号"], FUNCTIONS.index(row["功能"])))
    scene_rows.sort(key=lambda row: (row["章号"], int(row["场景序号"])))
    return chapter_rows, function_rows, scene_rows


def validate(chapter_rows: list[dict[str, str]], function_rows: list[dict[str, str]], scene_rows: list[dict[str, str]]) -> None:
    if len(chapter_rows) != 100:
        raise ValueError(f"章节总览行数异常：{len(chapter_rows)}")

    chapter_ids = [f"{i:04d}" for i in range(1, 101)]
    found_ids = [row["章号"] for row in chapter_rows]
    if found_ids != chapter_ids:
        raise ValueError("章节总览章号不连续或排序异常")

    chapter_map = {row["章号"]: row for row in chapter_rows}
    func_group: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
    for row in function_rows:
        func_group.setdefault(row["章号"], []).append(row)

    scene_group: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
    for row in scene_rows:
        scene_group.setdefault(row["章号"], []).append(row)

    for chapter_id, chapter_row in chapter_map.items():
        total = int(chapter_row["总字数"])
        group = func_group.get(chapter_id, [])
        if len(group) != len(FUNCTIONS):
            raise ValueError(f"{chapter_id} 功能分类行数异常：{len(group)}")
        func_sum = sum(int(item["字数"]) for item in group)
        if func_sum != total:
            raise ValueError(f"{chapter_id} 功能分类合计 {func_sum} != {total}")

        scenes = scene_group.get(chapter_id, [])
        if len(scenes) != int(chapter_row["场景段落数"]):
            raise ValueError(f"{chapter_id} 场景数不一致")
        scene_sum = sum(int(item["字数"]) for item in scenes)
        if scene_sum != total:
            raise ValueError(f"{chapter_id} 场景字数合计 {scene_sum} != {total}")


def build_markdown(
    chapter_rows: list[dict[str, str]],
    function_rows: list[dict[str, str]],
    scene_rows: list[dict[str, str]],
) -> str:
    total_words = sum(int(row["总字数"]) for row in chapter_rows)
    function_totals = OrderedDict((name, 0) for name in FUNCTIONS)
    for row in function_rows:
        function_totals[row["功能"]] += int(row["字数"])

    overview_headers = [
        "章号", "章节", "总字数", "场景段落数", "平均场景段落字数", "语言描写字数", "动作描写字数",
        "神态描写字数", "环境描写字数", "心理认知字数", "设定信息字数", "场景推进字数", "人物物件字数",
    ]
    overview_rows = [[row[h] for h in overview_headers] for row in chapter_rows]

    total_headers = ["功能", "一百章字数", "一百章占比"]
    total_rows = [
        [name, str(value), format_pct(value * 100 / total_words if total_words else 0)]
        for name, value in function_totals.items()
    ]

    function_headers = ["章号", "章节", "场景推进", "动作描写", "语言描写", "神态描写", "环境描写", "心理认知", "设定信息", "人物物件", "其他", "合计"]
    function_group: OrderedDict[str, dict[str, str]] = OrderedDict()
    for row in function_rows:
        bucket = function_group.setdefault(row["章号"], {"章号": row["章号"], "章节": row["章节"]})
        bucket[row["功能"]] = row["字数"]
    function_md_rows = []
    for chapter_id, row in function_group.items():
        chapter_total = next(item["总字数"] for item in chapter_rows if item["章号"] == chapter_id)
        function_md_rows.append([
            row["章号"],
            row["章节"],
            row["场景推进"],
            row["动作描写"],
            row["语言描写"],
            row["神态描写"],
            row["环境描写"],
            row["心理认知"],
            row["设定信息"],
            row["人物物件"],
            row["其他"],
            chapter_total,
        ])

    scene_headers = ["章号", "章节", "场景序号", "场景段落", "字数", "占本章比例"]
    scene_md_rows = [[row[h] for h in scene_headers] for row in scene_rows]

    lines = [
        "# 第001-100章拆书统计",
        "",
        "- 来源：按真实章节拆出的第 1-100 章。",
        "- 章节总字数：不计标题，去掉空白字符，保留标点。",
        "- 合并为章节总览、功能分类、场景段落字数三类。",
        "- 功能分类按片段主功能估算，各类合计等于章节总字数。",
        "",
        "## 章节总览",
        "",
        md_table(overview_headers, overview_rows),
        "",
        "## 一百章功能合计",
        "",
        md_table(total_headers, total_rows),
        "",
        "## 分章功能字数",
        "",
        md_table(function_headers, function_md_rows),
        "",
        "## 场景段落字数",
        "",
        md_table(scene_headers, scene_md_rows),
        "",
        "## 文件",
        "",
        "- 第001-100章_章节总览.csv",
        "- 第001-100章_功能分类.csv",
        "- 第001-100章_场景段落.csv",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    chapter_rows, function_rows, scene_rows = collect_rows()
    validate(chapter_rows, function_rows, scene_rows)

    write_csv(ROOT / f"{OUT_PREFIX}_章节总览.csv", chapter_rows, list(chapter_rows[0].keys()))
    write_csv(ROOT / f"{OUT_PREFIX}_功能分类.csv", function_rows, list(function_rows[0].keys()))
    write_csv(ROOT / f"{OUT_PREFIX}_场景段落.csv", scene_rows, list(scene_rows[0].keys()))

    md = build_markdown(chapter_rows, function_rows, scene_rows)
    (ROOT / f"{OUT_PREFIX}_拆书统计.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
