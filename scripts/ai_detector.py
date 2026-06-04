#!/usr/bin/env python3
"""
AI 味检测器
量化文章的"AI 味"有多重
各维度 0-100 分，越低越像人写的
用法：
    python ai_detector.py <文件.md>
    python ai_detector.py --text "要分析的文本"
    python ai_detector.py --title-check "要评分的标题"
    python ai_detector.py <文件> --json
    python ai_detector.py <文件> --no-code    # 排除代码块内的内容
注意事项：
    Windows 中文环境下如遇 UnicodeEncodeError，使用：
        python -X utf8 ai_detector.py <参数>
    或设置环境变量：
        set PYTHONIOENCODING=utf-8
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

# 在 Windows 下强制 UTF-8 输出，避免 GBK 编码崩溃
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# AI 套话模式（正则）
CLICHE_PATTERNS = [
    r"在当今.{0,10}[时代年世]",
    r"在.{0,10}[背景情况]下",
    r"不可忽视",
    r"值得注意的是",
    r"不难发现",
    r"显而易见",
    r"归根结底",
    r"不可否认",
    r"不可否认的是",
    r"某种意义上",
    r"某种程度上",
    r"总而言之",
    r"综上所述",
    r"从这个角度来看",
    r"有鉴于此",
    r"基于此",
    r"毫无疑问",
    r"必须承认",
    r"相信大家都",
    r"每个人都",
    r"随着.{0,15}[发展进步]",
    r"不仅.{0,30}而且",
    r"一方面.{0,30}另一方面",
    r"首先.{0,50}其次.{0,50}最后",
    r"让我们.{0,10}[看看来]",
    r"接下来.{0,10}[看看来]",
    r"非常.{0,5}重要",
    r"极其.{0,5}重要",
    r"至关重要",
    r"具有重要意义",
    r"发挥着.{0,10}作用",
    r"起到.{0,10}作用",
    r"日益.{0,5}重要",
    r"不断.{0,5}[发展进步]",
    r"快速.{0,5}发展",
    r"迎来.{0,10}机遇",
    r"面临.{0,10}挑战",
    r"只有.{0,20}才能",
    r"只要.{0,20}就",
]

# 空洞修饰词（弱、模糊的词）
EMPTY_MODIFIERS = [
    "重要的", "显著的", "关键的", "核心的", "主要的",
    "巨大的", "深远的", "积极的", "有效的", "合理的",
    "全面的", "系统的", "深入的", "充分的", "必要的",
    "一定程度上", "某种程度上", "某种意义上",
]

# 过渡词（适度使用是好的，过度使用是 AI 特征）
TRANSITION_WORDS = [
    "首先", "其次", "再次", "最后", "总之", "综上所述",
    "此外", "另外", "而且", "同时", "与此同时",
    "然而", "但是", "不过", "尽管如此",
    "因此", "所以", "于是", "由此",
    "值得注意的是", "需要指出的是", "必须强调的是",
    "换句话说", "简而言之", "归根到底",
    "具体来说", "实际上", "事实上",
]

# 情绪标记（中文）
EMOTION_WORDS = [
    "喜欢", "讨厌", "开心", "难过", "兴奋", "失望",
    "惊喜", "郁闷", "爽", "烦", "怕", "担心",
    "期待", "怀念", "感动", "气愤", "无语",
    "真心", "其实", "说实话", "坦白讲", "不瞒你说",
    "我觉得", "我认为", "我感觉", "我猜",
    "哈哈", "嘿嘿", "啊", "呢", "吧", "嘛",
]

# 主观标记
SUBJECTIVE_MARKS = [
    "我觉得", "我认为", "我感觉", "我猜", "我想",
    "我喜欢", "我讨厌", "我推荐", "我建议",
    "我的经验", "我的看法", "我的理解",
    "说实话", "坦白讲", "不瞒你说", "说句实话",
    "个人建议", "个人观点", "个人经验",
]


def strip_code_blocks(text):
    """移除代码块和行内代码，避免把示例代码中的内容误判为套话。
    保留换行结构以保证句长检测的准确性。"""
    # 移除围栏代码块（```...```）
    stripped = re.sub(r'```[`]*(?:.*?)```', '', text, flags=re.DOTALL)
    # 如果代码块没有闭合（只有开标记），从开标记删到文末
    stripped = re.sub(r'```.*$', '', stripped, flags=re.DOTALL)
    # 移除行内代码 `...`（但保留 Markdown 反引号内的普通文字）
    stripped = re.sub(r'`([^`]{1,200})`', ' ', stripped)
    return stripped


def count_matches(text, patterns):
    """统计正则匹配次数"""
    text_lower = text.lower()
    total = 0
    details = []
    for pat in patterns:
        matches = re.findall(pat, text_lower)
        if matches:
            total += len(matches)
            details.append((pat, len(matches)))
    return total, details


def check_cliches(text):
    """检查套话密度。返回分数 (0-100，越高越 AI)"""
    total, details = count_matches(text, CLICHE_PATTERNS)
    wc = len(text)
    if wc == 0:
        return 100, []
    freq = (total * 500) / wc
    if freq <= 0.5:
        score = 10
    elif freq <= 1:
        score = 20
    elif freq <= 2:
        score = 40
    elif freq <= 3:
        score = 60
    elif freq <= 5:
        score = 80
    else:
        score = 100
    return score, sorted(details, key=lambda x: x[1], reverse=True)[:8]


def check_sentence_variety(text):
    """检查句长多样性"""
    sentences = [s.strip() for s in re.split(r'[。！？.!?]+', text) if len(s.strip()) > 3]
    if len(sentences) < 3:
        return 50
    lengths = [len(s) for s in sentences]
    avg = sum(lengths) / len(lengths)
    variance = sum((l - avg) ** 2 for l in lengths) / len(lengths)
    std = variance ** 0.5
    if std > 15:
        return 10
    elif std > 10:
        return 25
    elif std > 5:
        return 50
    else:
        return 80


def check_transitions(text):
    """检查过渡词密度"""
    total = sum(text.count(w) for w in TRANSITION_WORDS)
    wc = len(text)
    if wc == 0:
        return 50
    density = (total * 500) / wc
    if density <= 2:
        return 10
    elif density <= 4:
        return 30
    elif density <= 6:
        return 50
    elif density <= 8:
        return 70
    return 90


def check_emotion(text):
    """检查情感温度（分数越低越温暖）"""
    count = sum(1 for w in EMOTION_WORDS if w in text)
    wc = len(text)
    if wc == 0:
        return 85
    density = (count * 1000) / wc
    if density >= 5:
        return 10
    elif density >= 3:
        return 25
    elif density >= 2:
        return 45
    elif density >= 1:
        return 65
    return 85


def check_details(text):
    """检查具体性/细节密度"""
    numbers = len(re.findall(r'(?<!\d)\d{2,4}(?!\d|[年月日])', text))
    years = len(re.findall(r'20\d{2}', text))
    percentages = len(re.findall(r'\d+%|百分之\d+', text))
    total = numbers + years + percentages
    wc = len(text)
    if wc == 0:
        return 90
    density = (total * 1000) / wc
    if density >= 8:
        return 10
    elif density >= 5:
        return 25
    elif density >= 3:
        return 45
    elif density >= 1:
        return 70
    return 90


def check_subjectivity(text):
    """检查个人主观性"""
    count = sum(1 for m in SUBJECTIVE_MARKS if m in text)
    wc = len(text)
    if wc == 0:
        return 80
    density = (count * 1000) / wc
    if density >= 3:
        return 10
    elif density >= 2:
        return 25
    elif density >= 1:
        return 50
    return 80


def analyze(text):
    """全面分析文本"""
    cliche_score, cliches = check_cliches(text)
    variety_score = check_sentence_variety(text)
    transition_score = check_transitions(text)
    emotion_score = check_emotion(text)
    detail_score = check_details(text)
    subjectivity_score = check_subjectivity(text)

    dimensions = {
        "cliche_density": {"score": cliche_score, "weight": 0.30,
                          "label": "套话密度", "target": "<20"},
        "sentence_variety": {"score": variety_score, "weight": 0.15,
                            "label": "句式多样性", "target": "<30"},
        "transition_density": {"score": transition_score, "weight": 0.15,
                              "label": "过渡词密度", "target": "<30"},
        "emotional_warmth": {"score": emotion_score, "weight": 0.15,
                            "label": "情感温度", "target": "<30"},
        "detail_density": {"score": detail_score, "weight": 0.15,
                          "label": "细节密度", "target": "<30"},
        "subjectivity": {"score": subjectivity_score, "weight": 0.10,
                        "label": "主观性", "target": "<30"},
    }

    total = int(sum(d["score"] * d["weight"] for d in dimensions.values()))

    if total <= 20:
        level = "几乎无AI味"
    elif total <= 40:
        level = "轻微AI味"
    elif total <= 60:
        level = "明显AI味"
    elif total <= 80:
        level = "重度AI味"
    else:
        level = "极重AI味"

    return {
        "total_score": total,
        "level": level,
        "dimensions": dimensions,
        "cliches_found": [(c[0], c[1]) for c in cliches],
    }


def score_title(title):
    """评分标题质量"""
    score = 0
    checks = {}

    # 长度
    tl = len(title)
    if 15 <= tl <= 28:
        checks["length"] = {"pass": True, "score": 2, "note": f"{tl}字，合适"}
        score += 2
    elif 10 <= tl < 15:
        checks["length"] = {"pass": True, "score": 1, "note": f"{tl}字，略短"}
        score += 1
    else:
        checks["length"] = {"pass": False, "score": 0, "note": f"{tl}字，需调整"}

    # 数字
    if re.search(r'\d', title):
        checks["number"] = {"pass": True, "score": 2, "note": "含数字"}
        score += 2
    else:
        checks["number"] = {"pass": False, "score": 0, "note": "无数字"}

    # 情绪词
    emotion_words = ["震惊", "真相", "秘密", "必看", "终于", "居然",
                     "难怪", "后悔", "神器", "绝杀"]
    has = any(w in title for w in emotion_words)
    checks["emotion"] = {"pass": has, "score": 1 if has else 0,
                        "note": "有情绪词" if has else "无情绪词"}
    score += 1 if has else 0

    # 悬念
    if "?" in title or "？" in title or "..." in title:
        checks["suspense"] = {"pass": True, "score": 2, "note": "有疑问或悬念"}
        score += 2
    else:
        checks["suspense"] = {"pass": False, "score": 0, "note": "无疑问或悬念"}

    # 无 AI 套话
    ai_phrases = ["不可忽视", "值得注意的是", "在当今"]
    has_ai = any(p in title for p in ai_phrases)
    checks["no_cliche"] = {"pass": not has_ai, "score": 1 if not has_ai else 0,
                          "note": "无套话" if not has_ai else "有套话"}
    score += 1 if not has_ai else 0

    grades = {8: "S", 6: "A", 4: "B", 0: "C"}
    grade = "C"
    for threshold, g in sorted(grades.items(), reverse=True):
        if score >= threshold:
            grade = g
            break

    return {"title": title, "score": score, "max": 9, "grade": grade, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description="AI 味检测器")
    parser.add_argument("file", nargs="?", help="要分析的 Markdown 文件")
    parser.add_argument("--text", help="直接分析的文本")
    parser.add_argument("--title-check", help="评分标题")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    parser.add_argument("--no-code", action="store_true",
                       help="排除代码块和行内代码中的内容（用于减少元讨论文章的假阳性）")
    args = parser.parse_args()

    if args.title_check:
        result = score_title(args.title_check)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    text = ""
    if args.text:
        text = args.text
    elif args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    else:
        parser.print_help()
        sys.exit(1)

    # 可选：排除代码块内容
    code_blocks_excluded = False
    if args.no_code:
        text = strip_code_blocks(text)
        code_blocks_excluded = True

    result = analyze(text)

    if args.json:
        output = result.copy()
        output["code_blocks_excluded"] = code_blocks_excluded
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(f"AI 味评分: {result['total_score']}/100 - {result['level']}")
        if code_blocks_excluded:
            print("（已排除代码块内容）")
        print()
        print("维度 breakdown:")
        # 使用 ASCII 字符替代 Unicode 方块，确保所有终端正常显示
        for key, d in result["dimensions"].items():
            filled = d["score"] // 5
            empty = 20 - filled
            bar = "#" * filled + "-" * empty
            print(f"  {d['label']}: [{bar}] {d['score']} (目标: {d['target']})")
        print()
        if result["cliches_found"]:
            print("发现的套话:")
            for c, n in result["cliches_found"]:
                print(f"  - {c} (x{n})")
        if code_blocks_excluded:
            print("\n注意：以上结果已排除代码块内容。如果文章主题涉及写作/套话讨论，")
            print("正文中的套话引用仍可能被计为假阳性，请结合人工判断使用。")


if __name__ == "__main__":
    main()
