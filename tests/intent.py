"""External intent study. Scripted responses, actual SQL, geometry and clicks."""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from engine.agents import Run, PROMPT_VERSION, dump
from engine.data import STATE, META, prepare
from engine.frame import frame, offline
from tests.tool_replies import reply

HERE = Path(__file__).parent
QUESTIONS = json.loads((HERE / "intent-questions.json").read_text("utf8"))
HOME = STATE / "intent"
RENDERERS = ("annual", "cohort", "routes")
ANNUAL = dict(
    method="按唯一论文计数。至少两个已知机构计入分子。单列可能因机构缺失而漏计的论文。"
           "区间以独立二项模型为条件，不能覆盖同一作者跨年重复或机构漏报。",
    queries={"annual": """SELECT year, COUNT(*) AS total, SUM(institutions >= 2) AS success,
 SUM(institutions < 2 AND missing_affiliations > 0) AS uncertain,
 json_group_array(paper_id) AS paper_ids
FROM (SELECT * FROM papers ORDER BY year, paper_id)
GROUP BY year ORDER BY year"""},
    operators=[
        dict(op="proportion.wilson", table="annual", success="success", total="total"),
        dict(op="proportion.newcombe", table="annual", success="success", total="total",
             order="year", output="contrast"),
        dict(op="proportion.cochran_armitage", table="annual", success="success", total="total",
             order="year", output="trend"),
    ],
)
COHORT = dict(
    method="仅使用点选年份。按不同论文数降序取前 40 名，末位并列全部纳入，再按作者 ID 排序。"
           "同一对作者每篇论文只计一次。以论文数加权划分社区，以无权最短路径计算标准化中介中心性。"
           "跨社区连接者须有跨社区邻居且中介中心性为正，按中介中心性降序排列，同分按 ID 升序。",
    queries={
        "people": """WITH selected AS (
 SELECT c.author_id AS id, a.name, c.paper_id
 FROM credits c JOIN authors a USING(author_id)
 JOIN papers p USING(paper_id) JOIN picked_annual s ON s.year=p.year
 ORDER BY c.author_id, c.paper_id
), ranked AS (
 SELECT id, name, COUNT(*) AS papers, json_group_array(paper_id) AS paper_ids,
 RANK() OVER(ORDER BY COUNT(*) DESC) AS place
 FROM selected GROUP BY id, name
)
SELECT * FROM ranked WHERE place <= 40 ORDER BY place, id""",
        "ties": """WITH matches AS (
 SELECT x.author_id AS source, y.author_id AS target, p.paper_id
 FROM credits x JOIN credits y ON x.paper_id=y.paper_id AND x.author_id < y.author_id
 JOIN people a ON a.id=x.author_id JOIN people b ON b.id=y.author_id
 JOIN papers p ON p.paper_id=x.paper_id JOIN picked_annual s ON s.year=p.year
 ORDER BY x.author_id, y.author_id, p.paper_id
)
SELECT source, target, COUNT(*) AS weight, json_group_array(paper_id) AS paper_ids
FROM matches GROUP BY source, target ORDER BY source, target""",
    },
    operators=[
        dict(op="graph." + name, table="people", key="id", edges="ties", source="source",
             target="target", weight="weight") for name in ("components", "louvain", "betweenness")
    ],
)


def planner(i):
    # Only this external fixture chooses specific designs. Retrieval runs in
    # the application as usual and rejects choices outside the actual shortlist.
    selected, card, rationale, other, other_card, basis, decision = [
        ("年度点估计与区间", "vis-interval-dot", "逐年显示原始比例和区间，另报首尾差与趋势检验。",
         "折线", "vis-discrete-series", "便于查看相邻年份的变化", "单线无法显示估计范围。"),
        ("作者合作网络", "vis-spring-links", "在入选作者之间保留每一条共同发文关系，点的大小由实算的桥梁指标决定。",
         "按列追踪关系", "vis-line-weave", "可单独定位每条关系", "本问更需要同时查看邻域和社区。"),
        ("按社区归组的合作路径", "vis-ancestor-routes", "复用已计算的社区和原始边，提供可调的共享路径并保留逐边查询。",
         "相似路径聚合", "vis-compatible-routes", "仅从路径几何获得聚合", "无法直接利用前一轮得到的社区结构。"),
    ][i]
    title = ["跨机构合作占比与不确定性", "活跃作者与跨社区连接者", "沿用相同关系，按社区查看"][i]
    design = dict(
        card=card, selected=selected, rationale=rationale,
        options=[dict(card=card, name=selected, basis=rationale, rejection=""),
                 dict(card=other_card, name=other, basis=basis, rejection=decision)],
        task=dict(why="discover", search="explore", action="compare" if i != 1 else "identify"),
        renderer="svg", libraries=["d3"], interactions=["hover", "selection", "keyboard"],
        primitives=[["d3.scaleLinear", "d3.line"], ["d3.forceSimulation", "d3.forceLink"],
                    ["d3.hierarchy", "d3.cluster", "d3.lineRadial"]][i],
    )
    if i == 0:
        design.update(marks=[dict(table="annual", tag="circle", key="year",
                                  channels=dict(x="year", y="rate"))],
                      axis=dict(discrete=True, compare=True, interval=["low95", "high95"]))
    else:
        design.update(marks=[
            dict(table="people", key="id", tag="circle", channels=dict(fill="community", r="betweenness")),
            dict(table="ties", tag="line" if i == 1 else "path", channels=dict(strokeWidth="weight")),
        ])
        if i == 2:
            design["hierarchy"] = dict(table="people", field="community")
            design["interactions"].append("adjust strength")
    return dict(mode="reuse" if i == 2 else "query", title=title, goal=QUESTIONS[i],
                scope=["快照内全部论文，按发表年份汇总。", "仅点选年份内发文量居前的作者，包含并列。",
                       "保留上一问全部原始行和权重，清除焦点选区。"][i],
                design=design, needs=(["intervals", "contrast", "trend"] if i == 0
                                      else ["connectivity", "groups", "bridges"]))


def scripted(i):
    code = (HERE / "renderers" / (RENDERERS[i] + ".js")).read_text("utf8")
    # The last response is resolved only when the Reviewer receives verified results.
    review = dict(decision="pass", note="脚本化验收响应。几何和数值另由程序独立检查。")
    answers = [planner(i)]
    if i < 2:
        answers.append((ANNUAL, COHORT)[i])
    return [*answers, code, review]


def contrast_caption(contrast, trend):
    lo, hi = contrast["low95"], contrast["high95"]
    conclusion = ("区间整体高于零，首尾占比上升" if lo > 0 else
                  "区间整体低于零，首尾占比下降" if hi < 0 else
                  "区间包含零，尚无法确定首尾变化的方向")
    statistic = "趋势检验不可计算，观测结果无变异。" if trend["z"] is None else ""
    return (f"{contrast['last']} 年减 {contrast['first']} 年为 "
            f"{contrast['difference']*100:+.2f} 个百分点，95% 区间 "
            f"[{lo*100:+.2f}, {hi*100:+.2f}]。{conclusion}。{statistic}"
            "模型假定论文独立，机构信息缺失仍会影响结果。")


def measured_caption(inputs, parent):
    tables = inputs["tables"]
    if "contrast" in tables:
        return contrast_caption(tables["contrast"]["sample"][0], tables["trend"]["sample"][0])
    counts = inputs["checks"]["byTable"]
    source = inputs.get("inherited_from_parent", inputs)
    if source is not inputs:
        proof = inputs["execution"]
        assert proof["parent"] == parent["id"] and proof["identical_rows_and_order"]
        assert proof["new_queries"] == proof["new_operators"] == 0
        assert source["measurements"] == parent["measurements"]
    groups = next(m["groups"] for m in source["measurements"] if m["op"] == "graph.louvain")
    caption = f"{counts['people']} 位作者，{counts['ties']} 对合作，{groups} 个社区。"
    if inputs["queries"]:
        return caption + "中介中心性描述网络位置，无法证明因果影响。"
    current = inputs["checks"]["views"][0]
    before = next(v for v in parent["checks"]["views"]
                  if (v["width"], v["height"]) == (current["width"], current["height"]))
    a, b = before["network"], current["network"]
    if b.get("baseline_id") != parent["id"] or any(v.get("edge_crossings") is None for v in (a, b)):
        return caption + "两图缺少可直接比较的路径测量。"
    return (caption + f"在 {current['width']} × {current['height']} 视口，"
            f"交叉边对从 {a['edge_crossings']} 变为 {b['edge_crossings']}，"
            f"节点与边遮挡从 {a['node_edge_occlusion']} 变为 {b['node_edge_occlusion']}。")


def browser(folder, i):
    clean = {k: v for k, v in os.environ.items() if not any(
        word in k.upper() for word in ("KEY", "TOKEN", "AUTH", "SECRET", "PASSWORD", "ENDPOINT")
    )}
    subprocess.run(["node", "tests/intent-capture.mjs", str(folder), str(i+1)],
                   check=True, env=clean, timeout=50)
    return json.loads((folder / f"q{i+1}.display.json").read_text("utf8"))


def run_one(folder, i, parent, selection):
    responses = scripted(i)
    (folder / f"q{i+1}.mock.json").write_text(dump(responses), "utf8")
    queue = iter(responses)
    job = None

    def mock_response(*args, **kwargs):
        message = next(queue, None)
        if message is None:
            detail = next((e["detail"] for e in reversed(job.events) if e.get("stage")), "end of script")
            raise AssertionError("Unexpected repair in this mock fixture: " + detail)
        if message is responses[-1]:
            inputs = json.loads(kwargs["json"]["messages"][-1]["content"])
            message["caption"] = measured_caption(inputs, parent)
            (folder / f"q{i+1}.mock.json").write_text(dump(responses), "utf8")
        return reply(message, kwargs['json'], tokens=0)

    with patch("engine.agents.configuration", return_value=(
        dict(provider="mock", model="scripted-intent", live=False), "local-fixture", "http://127.0.0.1/"
    )), patch("engine.agents.requests.post", side_effect=mock_response) as mock:
        job = Run(QUESTIONS[i], parent, selection)
        try:
            doc = job.run()
        finally:
            (folder / f"q{i+1}.trace.json").write_text(dump(job.trace), "utf8")
    if mock.call_count != len(responses):
        raise AssertionError("Unexpected number of simulated responses")
    doc.update(mock=True, scripted_calls=doc["calls"], calls=0, cost_usd=0,
               title="模拟演示 · " + doc["title"])
    for e in doc["trace"]:
        if e.get("prompt_version"):
            e.update(mock=True, cost_usd=0)
    (folder / f"q{i+1}.json").write_text(dump(doc), "utf8")
    (folder / f"q{i+1}.html").write_text(offline(doc), "utf8")
    (folder / f"q{i+1}.frame").write_text(frame(doc), "utf8")
    return doc, browser(folder, i)


def run():
    prepare()
    name = datetime.now(timezone.utc).strftime("mock-%Y%m%dT%H%M%SZ-") + uuid4().hex[:8]
    folder = HOME / name
    folder.mkdir(parents=True)
    manifest = dict(mode="scripted mock", snapshot=META["sha256"], prompt_version=PROMPT_VERSION,
                    real_model_calls=0, provider_cost_usd=0, questions=QUESTIONS, turns=[], status="running")
    start = time.monotonic()
    parent, selected = None, {}
    try:
        for i in range(len(QUESTIONS)):
            doc, capture = run_one(folder, i, parent, selected)
            if i == 0:
                selected = capture["selection"]
                if not selected.get("annual"):
                    raise AssertionError("Missing browser selection")
            else:
                selected = {}
            if i == 2 and (doc["tables"] != parent["tables"] or doc["fingerprint"] != parent["fingerprint"]):
                raise AssertionError("Changed population in the third turn")
            parent = doc
            summary = dict(id=doc["id"], fingerprint=doc["fingerprint"], scripted_calls=doc["scripted_calls"],
                           card=doc["card"]["id"], rows={k: len(v) for k, v in doc["tables"].items()})
            manifest["turns"].append(summary)
            print("Q"+str(i+1), summary, flush=True)
        manifest.update(status="rendered")
        (folder / "manifest.json").write_text(dump(manifest), "utf8")
        subprocess.run([sys.executable, "-X", "utf8", "-m", "tests.audit", "--intent", str(folder)],
                       check=True, timeout=60)
        manifest["status"] = "audited"
    except Exception as error:
        # Keep bounded information even for unsuccessful attempts. Never dump HTTP arguments.
        manifest.update(status="failed", failure_type=type(error).__name__)
        raise
    finally:
        manifest["elapsed_s"] = round(time.monotonic() - start, 3)
        (folder / "manifest.json").write_text(dump(manifest), "utf8")
    (HOME / "latest-mock.json").write_text(dump({"directory": name}), "utf8")
    print("Audited offline study:", folder)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", help="Print the deferred command checklist only")
    args = cli.parse_args()
    if args.live:
        print((HERE.parent / "docs/intent-live.md").read_text("utf8"))
    else:
        run()
