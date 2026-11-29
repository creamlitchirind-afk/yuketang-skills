# -*- coding: utf-8 -*-
"""学习通巡检汇总与 D4 增量对比（本地，不接浏览器）。

用法：
  python report_xt.py           只打印，不写基线
  python report_xt.py --final   写 baseline_xt.json / 存档 runs/ / 写 last_report_xt.md

对比范围：课程新增/本次未出现/状态变化、资料新增/本次未出现/大小变化、
作业新增/本次未出现/状态变化、章节任务点进度。资料只覆盖 scan 采集的当前目录。
"""
import json
import os
import sys
import time

BASE = os.environ.get("XT_WATCH_DIR") or os.path.join(os.path.expanduser("~"), "xt_watch")
STATE = os.path.join(BASE, "xt_state.json")
BASE_FILE = os.path.join(BASE, "baseline_xt.json")
RUNS = os.path.join(BASE, "runs")
LASTREP = os.path.join(BASE, "last_report_xt.md")


def load(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default if default is not None else {}


def pick_classes(courses):
    """同标题多班次归并；返回 (分组统计, 每组班次列表)。已结束课程不展示。"""
    groups = {}
    for c in courses:
        if (c.get("status") or "") == "已结束":
            continue
        groups.setdefault(c.get("title") or c.get("clazzid"), []).append(c)
    return groups, list(groups.values())


def score_of(cid, scan, scores):
    sc = scores.get(cid) or {}
    sk = scan.get(cid) or {}
    ch = sk.get("chapter") or {}
    st = sk.get("study") or {}
    wk = sk.get("work") or {}
    materials = sk.get("materials") or {}
    task = st.get("task") or sc.get("task")
    return {
        "done": ch.get("done") if ch.get("done") is not None else (task[0] if task else None),
        "total": ch.get("total") if ch.get("total") is not None else (task[1] if task else None),
        "work_pr": wk.get("progress") or "",
        "work_rows": wk.get("rows") or [],
        "unsub": wk.get("unsub") or [],
        "materials": materials.get("rows") if isinstance(materials, dict) else materials,
        "task": task,
        "att": sc.get("attendance"),
        "rate": sc.get("rate") or "",
        "rank": sc.get("rank") or "",
        "points": sc.get("points"),
        "online": sc.get("online"),
    }


def best_of(arr, scan, scores):
    """同一门课多个班次时，选信息量最大的那个班次展示。"""
    best, best_weight = None, -1
    for c in arr:
        d = score_of(c["clazzid"], scan, scores)
        w = 0
        if d["done"] is not None:
            w += (d["done"] or 0) * 10 + 1
        w += len(d["work_rows"])
        if d["task"]:
            w += d["task"][0]
        if w > best_weight:
            best, best_weight = (c, d), w
    return best


def _unique_keyed(rows, key_of):
    """按稳定键归并，重复键保留为 #2/#3，避免静默覆盖。"""
    out = {}
    for row in rows:
        base = key_of(row)
        if not base:
            continue
        key = base
        n = 2
        while key in out:
            key = "%s#%d" % (base, n)
            n += 1
        out[key] = row
    return out


def _work_rows(rows):
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        title = (row.get("t") or row.get("title") or "").strip()
        if title:
            out.append({"title": title, "status": (row.get("s") or row.get("status") or "").strip()})
    return out


def _material_rows(rows):
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        name = (row.get("name") or "").strip()
        if not name:
            continue
        out.append({
            "dataId": str(row.get("dataId") or ""),
            "name": name,
            "size": (row.get("size") or "").strip(),
            "folder": bool(row.get("folder")),
        })
    return out


def snapshot_of(c, scan, scores):
    cid = str(c.get("clazzid") or "")
    d = score_of(cid, scan, scores)
    works = _work_rows(d["work_rows"])
    unsub = list(dict.fromkeys(d["unsub"] + [w["title"] for w in works if "未交" in w["status"]]))
    return {
        "title": c.get("title") or cid,
        "status": c.get("status") or "进行中",
        "done": d["done"],
        "total": d["total"],
        "unsub": unsub,
        "work_rows": works,
        "materials": _material_rows(d["materials"]),
    }


def _work_map(item):
    return _unique_keyed(item.get("work_rows") or [], lambda w: w.get("title") or "")


def _material_map(item):
    return _unique_keyed(
        item.get("materials") or [],
        lambda m: ("dataId:" + m.get("dataId", "")) if m.get("dataId")
        else (("folder:" if m.get("folder") else "name:") + (m.get("name") or "")),
    )


def _progress(item):
    done, total = item.get("done"), item.get("total")
    return "-" if done is None and not total else "%s/%s" % (done if done is not None else "?", total or "?")


def diff_snapshots(old_base, current_courses, current_items):
    """返回可打印的增量分类；缺旧字段时不臆测新增。"""
    diff = {k: [] for k in (
        "course_added", "course_missing", "course_status", "course_renamed",
        "material_added", "material_missing", "material_changed",
        "work_added", "work_missing", "work_status", "new_unsub", "chapter_changed",
    )}
    if not old_base:
        return diff

    old_courses = old_base.get("courses") or {}
    if not old_courses:
        old_courses = {
            str(cid): {"title": title, "status": ""}
            for cid, title in (old_base.get("course_names") or {}).items()
        }

    for cid, cur in current_courses.items():
        old = old_courses.get(cid)
        title = cur.get("title") or cid
        if old_courses and not old:
            diff["course_added"].append("新增课程：%s" % title)
            continue
        if not old:
            continue
        old_status = old.get("status") or ""
        new_status = cur.get("status") or "进行中"
        if old_status and old_status != new_status:
            diff["course_status"].append("课程状态：%s（%s→%s）" % (title, old_status, new_status))
        old_title = old.get("title") or ""
        if old_title and old_title != title:
            diff["course_renamed"].append("课程更名：%s→%s" % (old_title, title))

    for cid, old in old_courses.items():
        if cid not in current_courses:
            diff["course_missing"].append("课程本次未出现：%s" % (old.get("title") or cid))

    old_items = old_base.get("items") or {}
    for cid, cur in current_items.items():
        old = old_items.get(cid)
        if not old:
            continue
        title = cur.get("title") or old.get("title") or cid

        if "materials" in old:
            old_m, new_m = _material_map(old), _material_map(cur)
            for key, m in new_m.items():
                if key not in old_m:
                    diff["material_added"].append("【%s】新增资料：%s" % (title, m["name"]))
                    continue
                before = old_m[key]
                changes = []
                if (before.get("name") or "") != m["name"]:
                    changes.append("名称 %s→%s" % (before.get("name") or "-", m["name"]))
                if (before.get("size") or "") != m["size"]:
                    changes.append("大小 %s→%s" % (before.get("size") or "-", m["size"] or "-"))
                if bool(before.get("folder")) != bool(m["folder"]):
                    changes.append("文件/文件夹属性变化")
                if changes:
                    diff["material_changed"].append("【%s】资料变化：%s（%s）" % (title, m["name"], "；".join(changes)))
            for key, m in old_m.items():
                if key not in new_m:
                    diff["material_missing"].append("【%s】资料本次未出现：%s" % (title, m.get("name") or key))

        changed_work_titles = set()
        if "work_rows" in old:
            old_w, new_w = _work_map(old), _work_map(cur)
            for key, w in new_w.items():
                if key not in old_w:
                    diff["work_added"].append("【%s】新增作业：%s（%s）" % (title, w["title"], w["status"] or "状态未标注"))
                    changed_work_titles.add(w["title"])
                    continue
                before_status = old_w[key].get("status") or ""
                if before_status != w["status"]:
                    diff["work_status"].append("【%s】作业状态：%s（%s→%s）" % (
                        title, w["title"], before_status or "未标注", w["status"] or "未标注"))
                    changed_work_titles.add(w["title"])
            for key, w in old_w.items():
                if key not in new_w:
                    diff["work_missing"].append("【%s】作业本次未出现：%s" % (title, w.get("title") or key))

        old_unsub = set(old.get("unsub") or [])
        for name in cur.get("unsub") or []:
            if name not in old_unsub and name not in changed_work_titles:
                diff["new_unsub"].append("【%s】新增未交：%s" % (title, name))

        if "done" in old and "total" in old and _progress(old) != _progress(cur):
            diff["chapter_changed"].append("【%s】章节任务点：%s→%s" % (title, _progress(old), _progress(cur)))

    return diff


def format_diff(old_base, diff):
    if not old_base:
        return ["首次基线：只记录当前状态，不把首次出现判为新增。"]
    stamp = old_base.get("updated_at") or "上次基线"
    lines = ["增量（相对 %s）" % stamp]
    entries = [x for values in diff.values() for x in values]
    lines.extend("- " + x for x in entries)
    if not entries:
        lines.append("- 无变化")
    return lines


def main(final=False):
    st = load(STATE)
    base = load(BASE_FILE)
    courses = st.get("courses") or []
    scan = st.get("scan") or {}
    scores = st.get("scores") or {}
    old_items = base.get("items") or {}
    groups, reps = pick_classes(courses)

    current_courses = {
        str(c.get("clazzid")): {"title": c.get("title") or str(c.get("clazzid")), "status": c.get("status") or "进行中"}
        for c in courses if c.get("clazzid")
    }
    current_items = {
        str(c.get("clazzid")): snapshot_of(c, scan, scores)
        for c in courses if c.get("clazzid")
    }
    diff = diff_snapshots(base, current_courses, current_items)

    n_cls = sum(len(v) for v in groups.values())
    lines = ["共 %d 门课（%d 个班次）" % (len(groups), n_cls)]
    lines.extend(format_diff(base, diff))

    fresh_by_cid = {}
    for cid, cur in current_items.items():
        old_unsub = set((old_items.get(cid) or {}).get("unsub") or [])
        fresh_by_cid[cid] = {x for x in cur.get("unsub") or [] if x not in old_unsub} if base else set()

    for arr in reps:
        title = arr[0].get("title")
        c, d = best_of(arr, scan, scores)
        cid = c["clazzid"]
        bullets = []
        if d["done"] is not None and d["total"]:
            gap = d["total"] - d["done"]
            bullets.append("章节任务点 %s/%s（未完成 %d）" % (d["done"], d["total"], gap))
        if d["unsub"]:
            fresh = fresh_by_cid.get(cid) or set()
            names = ["%s%s" % (x, "（新增）" if x in fresh else "") for x in d["unsub"]]
            bullets.append("未交作业：%s" % "、".join(names))
        elif d["work_pr"] and not d["work_pr"].startswith("0/0"):
            bullets.append("作业 %s" % d["work_pr"])
        if d["att"] and sum(d["att"]) > 0:
            bullets.append("签到 出勤 %d / 缺勤 %d（出勤率 %s）" % (d["att"][0], d["att"][1], d["rate"] or "-"))
        if bullets:
            lines.append("")
            lines.append("**%s**" % title)
            lines.extend("- " + b for b in bullets)
        else:
            bits = []
            if d["task"]:
                bits.append("任务点 %d/%d" % (d["task"][0], d["task"][1]))
            if d["points"] is not None:
                bits.append("积分 %g" % d["points"])
            if d["rank"]:
                bits.append("排名 %s" % d["rank"])
            if d["rate"]:
                bits.append("出勤率 %s" % d["rate"])
            if d["online"] is not None:
                bits.append("在线学习 %d 次" % d["online"])
            if bits:
                lines.append("- %s：%s" % (title, "、".join(bits)))

    if not scores:
        lines.append("NEED_SCORES")

    text = "\n".join(lines)
    print(text)
    if not final:
        return lines

    os.makedirs(BASE, exist_ok=True)
    base.update({
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "scope": [c["clazzid"] for c in courses],
        "course_names": {c["clazzid"]: c.get("title") for c in courses},
        "courses": current_courses,
        "items": current_items,
    })
    with open(BASE_FILE, "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=2)

    os.makedirs(RUNS, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    with open(os.path.join(RUNS, stamp + "_script.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    with open(os.path.join(BASE, "last_run_xt_%s.md" % stamp), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    with open(LASTREP, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return lines


if __name__ == "__main__":
    main("--final" in sys.argv)
