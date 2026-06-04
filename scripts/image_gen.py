#!/usr/bin/env python3
"""
AI 配图生成工具
支持智谱 CogView-4（API Key）和 Pollinations.ai（免费，降级方案）
用法：
    python image_gen.py "提示词" --output cover.png
    python image_gen.py --cover "文章标题" --topic "主题"
    python image_gen.py --batch prompts.json
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from urllib.parse import quote

# Windows 终端 GBK 编码兼容
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# ── 配置 ──────────────────────────────────────────────
ZHIPU_API_KEY = os.environ.get("ZHIPU_API_KEY", "")
ZHIPU_API_URL = "https://open.bigmodel.cn/api/paas/v4/images/generations"
ZHIPU_MODEL = "cogview-4"


def _load_config():
    """从 ~/.writing_agent/config.json 加载 API Key（环境变量优先）"""
    config_path = Path.home() / ".writing_agent" / "config.json"
    if config_path.exists():
        try:
            with open(config_path, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _get_api_key():
    """获取智谱 API Key：环境变量 > 配置文件"""
    global ZHIPU_API_KEY
    if ZHIPU_API_KEY:
        return ZHIPU_API_KEY
    config = _load_config()
    key = config.get("zhipu_api_key", "")
    if key:
        ZHIPU_API_KEY = key
    return ZHIPU_API_KEY


# ── 智谱 CogView-4（主方案）──────────────────────────
def generate_with_zhipu(prompt, output_path, size="1024x1024", quality="standard"):
    """使用智谱 CogView-4 生成图片，¥0.06/张"""
    api_key = _get_api_key()
    if not api_key:
        print("错误: 未设置 ZHIPU_API_KEY，请设置环境变量或写入 ~/.writing_agent/config.json",
              file=sys.stderr)
        return None

    payload = json.dumps({
        "model": ZHIPU_MODEL,
        "prompt": prompt,
        "size": size,
        "quality": quality,
        "watermark": False,
    }).encode("utf-8")

    req = urllib.request.Request(ZHIPU_API_URL, data=payload, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    })

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"智谱 API 错误 ({e.code}): {body}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"请求失败: {e}", file=sys.stderr)
        return None

    # 获取图片 URL — 同步接口直接返回结果，无 task_status 字段
    data_list = result.get("data", [])
    if not data_list or not data_list[0].get("url"):
        print(f"错误: API 未返回图片 URL, 完整响应: {json.dumps(result, ensure_ascii=False)}",
              file=sys.stderr)
        return None

    image_url = data_list[0]["url"]

    try:
        img_req = urllib.request.Request(image_url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })
        with urllib.request.urlopen(img_req, timeout=60) as resp:
            img_data = resp.read()
    except Exception as e:
        print(f"下载图片失败: {e}", file=sys.stderr)
        return None

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(img_data)
    return str(output)


# ── Pollinations.ai（降级方案）────────────────────────
def generate_with_pollinations(prompt, output_path, width=1024, height=768):
    """使用 Pollinations.ai 生成图片，免费但可能不可用"""
    encoded = quote(prompt)
    url = (f"https://image.pollinations.ai/prompt/{encoded}"
           f"?width={width}&height={height}&nologo=true&seed=42&enhance=true")

    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        return str(output)
    except Exception as e:
        print(f"Pollinations 降级方案也失败: {e}", file=sys.stderr)
        return None


# ── 统一入口 ──────────────────────────────────────────
def generate_image(prompt, output_path, size="1024x1024", quality="standard"):
    """生成图片：优先智谱，降级 Pollinations"""
    api_key = _get_api_key()

    if api_key:
        print(f"使用智谱 CogView-4 生成...")
        result = generate_with_zhipu(prompt, output_path, size, quality)
        if result:
            return result
        print("智谱生成失败，尝试降级方案...")

    print("使用 Pollinations.ai（免费）降级生成...")
    return generate_with_pollinations(prompt, output_path)


# ── 高层封装 ──────────────────────────────────────────
def generate_cover(title, topic, output_dir="~/.writing_agent/output/images"):
    """为文章生成封面图"""
    out = Path(output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)

    prompt = (
        f"专业文章封面插画，主题：{topic}，标题：{title}。"
        f"简洁现代的设计风格，适合公众号/博客封面使用，高质量，无文字覆盖，"
        f"构图有呼吸感，色彩克制，带有科技人文气息。"
    )

    # 公众号封面比例 900×383 接近 2.35:1，CogView 支持 1344x768（1.75:1）
    # 取接近比例
    path = out / "cover.png"
    result = generate_image(prompt, str(path), size="1344x768", quality="hd")
    if result:
        print(f"封面: {result}")
    return result


def generate_section_image(section_title, topic, index, output_dir):
    """为章节生成配图"""
    out = Path(output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)

    prompt = (
        f"简洁插画，主题与「{section_title}」相关，"
        f"属于「{topic}」领域。现代极简风格，编辑级设计质量，无文字。"
    )

    path = out / f"section_{index}.png"
    result = generate_image(prompt, str(path))
    if result:
        print(f"章节 {index}: {result}")
    return result


# ── CLI ───────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="生成 AI 配图")
    parser.add_argument("prompt", nargs="?", help="图片提示词")
    parser.add_argument("--output", "-o", default="image.png", help="输出路径")
    parser.add_argument("--cover", help="根据文章标题生成封面")
    parser.add_argument("--topic", help="主题，用于上下文")
    parser.add_argument("--section", help="章节标题")
    parser.add_argument("--index", type=int, default=1, help="章节序号")
    parser.add_argument("--output-dir", default="~/.writing_agent/output/images")
    parser.add_argument("--batch", help="从 JSON 批量生成")
    parser.add_argument("--size", default="1024x1024",
                        help="图片尺寸 (默认 1024x1024)")
    parser.add_argument("--quality", default="standard",
                        choices=["standard", "hd"], help="图片质量")
    args = parser.parse_args()

    if args.batch:
        with open(args.batch, encoding="utf-8") as f:
            items = json.load(f)
        for item in items:
            generate_image(
                item["prompt"], item["output"],
                size=item.get("size", "1024x1024"),
                quality=item.get("quality", "standard"),
            )
    elif args.cover:
        generate_cover(args.cover, args.topic or args.cover, args.output_dir)
    elif args.section:
        generate_section_image(
            args.section, args.topic or "", args.index, args.output_dir
        )
    elif args.prompt:
        generate_image(args.prompt, args.output, args.size, args.quality)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
