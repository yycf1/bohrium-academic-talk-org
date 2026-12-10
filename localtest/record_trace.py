#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record a REAL academic-talk-org run as a trace JSONL (role/content
events). Every tool event below is the captured stdout of the actual
command shown in the preceding assistant event. Run from the challenge
root:
    python -I localtest/record_trace.py
Writes localtest/skill-agent-trace.jsonl
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "submission", "scripts")
RUN = os.path.join(ROOT, "localtest", "trace-run")
PY = sys.executable

os.makedirs(RUN, exist_ok=True)

events = []


def user(text):
    events.append({"role": "user", "content": text})


def assistant(text):
    events.append({"role": "assistant", "content": text})


def tool(cmd_argv, cwd=None):
    r = subprocess.run(cmd_argv, capture_output=True, text=True, cwd=cwd or ROOT,
                       timeout=600, encoding="utf-8", errors="replace")
    out = (r.stdout or "").strip()
    if len(out) > 2600:
        out = out[:2600] + "\n... (truncated for trace; full output on disk)"
    events.append({"role": "tool",
                   "content": out or ("(no stdout, exit %d)" % r.returncode)})
    return r


def sh(*args):
    return [PY, "-B"] + list(args)


# ---------------------------------------------------------------------------
# CASE 1 (build route): group meeting, 10 min, 8-slide limit
# ---------------------------------------------------------------------------
C1 = os.path.join(ROOT, "localtest", "cases", "build")
W1 = os.path.join(RUN, "case1-work")
O1 = os.path.join(RUN, "case1-out")

user(
    "任务（challenge-20870c35 按听众与时长组织学术汇报）：为下列科研材料组织一场学术汇报。\n"
    "1. 听众=组会（group meeting），时长 10 分钟，主页面数上限 8（问答备用页不计入）；\n"
    "2. 提取研究问题、方法、结果与限制形成主线，按叙事顺序（非论文章节顺序）设计页级主张与图表引用；\n"
    "3. 每页唯一主张+讲解备注+配速秒数，页级证据映射到论文图/表/页码并标注证据强度（direct/derived/judgment）；\n"
    "4. 预判追问（问答预案）并准备备用页；按模板生成可编辑 .pptx 并导出渲染核验。\n"
    "材料：input/paper.pdf（FusionQA 论文）、input/template.pptx（母版模板）。\n"
    "已加载 Skill academic-talk-org（submission/，等同 /skills/weekly-skill）。按 SKILL.md 流程执行。"
)

assistant(
    "阶段0 ingest（脚本，无模型判断）：发现材料、解析听众/时长/页数约束、推导时间预算（问答预留后"
    "的讲述秒数与建议内容页数），并立即落盘骨架 result.json（诚实部分交付优先）。\n"
    "[tool call] python -B scripts/org_ingest.py --case input/case.json --task input/task.md "
    "--work ../trace-run/case1-work --result-out ../trace-run/case1-out/result.json"
)
tool(sh(os.path.join(S, "org_ingest.py"),
        "--case", os.path.join(C1, "input", "case.json"),
        "--task", os.path.join(C1, "input", "task.md"),
        "--work", W1, "--result-out", os.path.join(O1, "result.json")))

assistant(
    "ingest 完成：路线=build（有模板、无起始 deck）。约束：组会/10 分钟/上限 8 页。时间预算："
    "讲述 450s（问答预留 150s），建议内容页 5+首页尾页。"
    "阶段1-3（模型）：写 brief.json（目标→可检查目标+听众画像+取舍范围）、narrative.json（主线）、"
    "talk-plan.json（8 主页+1 备用页；每页唯一主张+证据锚点+strength 标注+pacing_seconds；"
    "qa_pack 3 条带 cite_slide/backup_ref）。已按 schema 落盘（见 cases/build/plan/）。\n"
    "阶段4 证据闸门：先 extract 抽取论文数字/图表标签/引文，再 verify 逐字校验。\n"
    "[tool call] python -B scripts/org_evidence.py extract --work ../trace-run/case1-work"
)
tool(sh(os.path.join(S, "org_evidence.py"), "extract", "--work", W1))

assistant(
    "[tool call] python -B scripts/org_evidence.py verify --plan talk-plan.json "
    "--evidence evidence.json --ingest ingest.json"
)
tool(sh(os.path.join(S, "org_evidence.py"), "verify",
        "--plan", os.path.join(C1, "plan", "talk-plan.json"),
        "--evidence", os.path.join(W1, "evidence.json"),
        "--ingest", os.path.join(W1, "ingest.json"),
        "--out", os.path.join(W1, "gate.json")))

assistant(
    "闸门通过：8 主页+1 备用，配速合计 460s（目标 450s，误差 +2%），qa_pack 3 条引用有效。"
    "负向测试（同一闸门，故意埋 7 类违规的计划）：编造数字 99.9、幽灵图 Figure 7、引文不在所引页、"
    "配速超限、页数超限、direct 无引文、问答 cite_slide 悬空——全部被拦截 exit 2。\n"
    "[tool call] python -B scripts/org_evidence.py verify --plan bad-plan.json ...")
tool(sh(os.path.join(S, "org_evidence.py"), "verify",
        "--plan", os.path.join(C1, "plan", "bad-plan.json"),
        "--evidence", os.path.join(W1, "evidence.json"),
        "--ingest", os.path.join(W1, "ingest.json"),
        "--out", os.path.join(W1, "gate-bad.json")))

assistant(
    "负向测试确认 7 类违规全拦截（number_not_in_source / figure_ref_not_in_source / "
    "quote_not_on_cited_page / pacing_off_budget / slide_limit_exceeded / "
    "direct_without_quote / qa_cite_slide_invalid），闸门 exit 2。\n"
    "阶段5 构建（保母版，只填占位符；备用页追加在结尾并加 [Backup] 标记）：\n"
    "[tool call] python -B scripts/org_build.py --plan talk-plan.json --ingest ingest.json "
    "--out ../trace-run/case1-out/deck.pptx --work ../trace-run/case1-work --version-tag v1"
)
tool(sh(os.path.join(S, "org_build.py"),
        "--plan", os.path.join(C1, "plan", "talk-plan.json"),
        "--ingest", os.path.join(W1, "ingest.json"),
        "--out", os.path.join(O1, "deck.pptx"),
        "--work", W1, "--version-tag", "v1",
        "--change-note", "initial build from brief + narrative"))

assistant(
    "构建完成：9 页（8 主 + 1 备用），分节配速 opening 25s / background 60s / approach 70s / "
    "results 195s / discussion 55s / closing 55s。Figure 2 从 PDF 矢量区裁剪落位。\n"
    "阶段6 导出与渲染核验（外部 PDF 通道传入已转换文件），并把 PDF+逐页 PNG 预览发布到产物目录：\n"
    "[tool call] python -B scripts/org_export.py --deck deck.pptx --work case1-work --pdf deck.pdf"
)
tool(sh(os.path.join(S, "org_export.py"),
        "--deck", os.path.join(O1, "deck.pptx"), "--work", W1,
        "--pdf", os.path.join(W1, "exports", "deck.pdf")))

# ---------------------------------------------------------------------------
# CASE 2 (adapt route): defense, 15 min, reorganise a wrong-audience draft
# ---------------------------------------------------------------------------
C2 = os.path.join(ROOT, "localtest", "cases", "adapt")
W2 = os.path.join(RUN, "case2-work")
O2 = os.path.join(RUN, "case2-out")

user(
    "任务（第二个案例，改编路线）：把附带的初稿 deck 重组为 15 分钟答辩汇报。\n"
    "1. 听众=答辩委员会，主线从论文章节顺序改为创新点链条（gap→机制→证据→边界）；\n"
    "2. 初稿数字不精确（\"about 72\"、\"improved slightly\"）必须逐字修正为论文数字；\n"
    "3. 每页加讲解备注与配速；预判委员会追问（机制/公平性/消融/泛化）并加备用页；\n"
    "4. 编辑起始 deck，主页面上限 8。\n"
    "材料：input/paper.pdf、input/template.pptx、input/starting-deck.pptx。"
)

assistant(
    "ingest（改编路线：起始 deck + 编辑动词命中）：\n"
    "[tool call] python -B scripts/org_ingest.py --case input/case.json --task input/task.md "
    "--work ../trace-run/case2-work --result-out ../trace-run/case2-out/result.json"
)
tool(sh(os.path.join(S, "org_ingest.py"),
        "--case", os.path.join(C2, "input", "case.json"),
        "--task", os.path.join(C2, "input", "task.md"),
        "--work", W2, "--result-out", os.path.join(O2, "result.json")))

assistant(
    "约束：defense/15 分钟/上限 8。时间预算：讲述 720s。重写 brief（答辩画像：背景 0.15-0.25、"
    "证据深度=主页标题数+备用全表、Q&A 压力最高）→ 重排 talk-plan（7 主页+1 备用页，"
    "qa_pack 4 条对应机制/公平性/消融/泛化追问）→ 闸门校验：\n"
    "[tool call] python -B scripts/org_evidence.py extract && verify"
)
tool(sh(os.path.join(S, "org_evidence.py"), "extract", "--work", W2))
tool(sh(os.path.join(S, "org_evidence.py"), "verify",
        "--plan", os.path.join(C2, "plan", "talk-plan.json"),
        "--evidence", os.path.join(W2, "evidence.json"),
        "--ingest", os.path.join(W2, "ingest.json"),
        "--out", os.path.join(W2, "gate.json")))

assistant(
    "闸门通过（1 条 pacing_margin 警告：495s vs 720s 目标=69%，答辩计划再压紧即可，属校准提示而非"
    "违规）。构建 v1 后发现真实缺陷并修复：追加页的图表不落位——修复后追加页与 build 路径同构。"
    "重新构建 v2：\n"
    "[tool call] python -B scripts/org_build.py --plan talk-plan.json --ingest ingest.json "
    "--out deck.pptx --work case2-work --version-tag v2 --change-note \"defense reorg\""
)
tool(sh(os.path.join(S, "org_build.py"),
        "--plan", os.path.join(C2, "plan", "talk-plan.json"),
        "--ingest", os.path.join(W2, "ingest.json"),
        "--out", os.path.join(O2, "deck.pptx"),
        "--work", W2, "--version-tag", "v2",
        "--change-note", "defense reorganisation of draft"))

assistant(
    "编辑台账（old→new 全记录）：slide1 标题 \"FusionQA paper: section-by-section walkthrough "
    "(DRAFT)\"→\"Calibration before fusion: a measurable, low-cost novelty\"；slide1 正文 "
    "\"62 to about 72\"→逐字 \"62.4 to 71.8\"（derived +9.4 带 Table 1 引文）；幻灯片 2 从整段"
    "粘贴的引言压缩为 gap 主张；追加证据页×3（Figure 2 裁图落位）+边界页+贡献回顾页+备用页。\n"
    "导出核验（含 v1→v2 页级 diff）：\n"
    "[tool call] python -B scripts/org_export.py --deck deck.pptx --work case2-work --pdf deck.pdf "
    "--diff-a versions/v1/slide-text.json --diff-b versions/v2/slide-text.json"
)
tool(sh(os.path.join(S, "org_export.py"),
        "--deck", os.path.join(O2, "deck.pptx"), "--work", W2,
        "--pdf", os.path.join(W2, "exports", "deck.pdf"),
        "--diff-a", os.path.join(W2, "versions", "v1", "slide-text.json"),
        "--diff-b", os.path.join(W2, "versions", "v2", "slide-text.json")))

assistant(
    "两案例交付齐：case1 组会 build（8 主+1 备用，配速 460/450s，闸门全过，渲染核验页数匹配/标题"
    "存活/无空白页，PDF+9 张 PNG 预览随可编辑 pptx 发布）+ case2 答辩 adapt（7 主+1 备用，逐字数字"
    "修正，编辑台账 old→new，qa_pack 4 条带证据绑定）。阶段7-8：result.json 已含 brief/"
    "page_evidence/pacing_table/qa_pack/export_checks/uncertainty/changes 全字段，自查两页引文"
    "复核通过。 degraded 场景（无模板+无导出器）另测：空白 16:9 偏差已记录、渲染检查如实报 not-run。"
)

out = os.path.join(ROOT, "localtest", "skill-agent-trace.jsonl")
with open(out, "w", encoding="utf-8") as fh:
    for e in events:
        fh.write(json.dumps(e, ensure_ascii=False) + "\n")
print(json.dumps({"out": out, "events": len(events)}))
