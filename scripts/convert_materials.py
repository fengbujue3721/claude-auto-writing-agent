#!/usr/bin/env python3
"""
多格式文档转换工具
将 Word、HTML、PDF、epub、Markdown、TXT 等格式统一转为纯文本，
存入 ~/.writing_agent/materials/ 供风格分析使用。

用法：
    python convert_materials.py <源目录或文件> [--output <目标目录>]
    python convert_materials.py ~/Documents/my_articles/  # 批量转换整个目录
    python convert_materials.py article.docx               # 转换单个文件
    python convert_materials.py . --recursive              # 递归搜索子目录

依赖（按需安装，缺什么装什么）：
    pip install python-docx          # Word .docx
    pip install beautifulsoup4       # HTML（web_search.py 已依赖）
    pip install pdfplumber           # PDF（推荐，比 PyPDF2 更准）
    pip install ebooklib             # epub

不支持的格式（mobi/AZW3/图片PDF）会跳过并给出转换建议。
"""
import argparse
import os
import re
import sys
from pathlib import Path

# 在 Windows 下强制 UTF-8
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def extract_txt(path):
    """纯文本文件，直接读取"""
    for encoding in ["utf-8", "gbk", "gb2312", "latin-1"]:
        try:
            with open(path, "r", encoding=encoding) as f:
                return f.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
    return None


def extract_markdown(path):
    """Markdown 文件，去掉常见格式标记但保留结构"""
    text = extract_txt(path)
    if text is None:
        return None
    # 去掉 YAML frontmatter
    text = re.sub(r'^---\n.*?\n---\n', '', text, flags=re.DOTALL)
    # 去掉代码块
    text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
    # 去掉图片链接 ![alt](url)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    # 去掉链接格式保留文字 [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # 去掉标题标记 #，保留文字
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # 去掉粗体/斜体标记
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    # 去掉行内代码
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # 去掉引用标记
    text = re.sub(r'^>\s?', '', text, flags=re.MULTILINE)
    # 去掉无序列表标记
    text = re.sub(r'^[\s]*[-*+]\s', '', text, flags=re.MULTILINE)
    # 去掉有序列表标记
    text = re.sub(r'^[\s]*\d+\.\s', '', text, flags=re.MULTILINE)
    # 压缩多余空行
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def extract_docx(path):
    """Word 文档"""
    try:
        from docx import Document
    except ImportError:
        return None, "请安装 python-docx: pip install python-docx"

    try:
        doc = Document(path)
        paragraphs = []
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text.strip())
        # 也尝试提取表格中的文字
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())
        return "\n\n".join(paragraphs)
    except Exception as e:
        return None, str(e)


def extract_html(path):
    """HTML 网页"""
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return None, "请安装 beautifulsoup4: pip install beautifulsoup4"

    try:
        text = extract_txt(path)
        if text is None:
            return None, "无法读取文件编码"
        soup = BeautifulSoup(text, "html.parser")
        # 移除 script/style/nav/footer
        for tag in soup(["script", "style", "nav", "footer", "header", "code", "pre"]):
            tag.decompose()
        # 提取正文
        body = soup.get_text(separator="\n")
        # 清理：压缩多余空行
        lines = [line.strip() for line in body.split("\n") if line.strip()]
        return "\n\n".join(lines)
    except Exception as e:
        return None, str(e)


def extract_pdf(path):
    """PDF 文件"""
    # 优先用 pdfplumber，回退到 PyPDF2
    text = None
    error = None

    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            pages = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    pages.append(page_text)
            if pages:
                return "\n\n".join(pages)
    except ImportError:
        pass
    except Exception as e:
        error = str(e)

    # pdfplumber 不可用或失败，尝试 PyPDF2
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(path)
        pages = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                pages.append(page_text)
        if pages:
            return "\n\n".join(pages)
        else:
            return None, "PDF 可能为扫描版图片，无法提取文字。建议使用 OCR 工具或 Calibre 转换。"
    except ImportError:
        return None, "请安装 pdfplumber 或 PyPDF2: pip install pdfplumber"
    except Exception as e:
        return None, f"{error or ''}; PyPDF2 also failed: {e}"


def extract_epub(path):
    """epub 电子书"""
    try:
        import ebooklib
        from ebooklib import epub
        from bs4 import BeautifulSoup
    except ImportError:
        return None, "请安装 ebooklib: pip install ebooklib（同时需要 beautifulsoup4）"

    try:
        book = epub.read_epub(path)
        chapters = []
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            soup = BeautifulSoup(item.get_content(), "html.parser")
            text = soup.get_text(separator="\n")
            lines = [line.strip() for line in text.split("\n") if line.strip()]
            if lines:
                chapters.append("\n\n".join(lines))
        return "\n\n---\n\n".join(chapters)
    except Exception as e:
        return None, str(e)


# 格式处理器映射
HANDLERS = {
    ".txt": ("TXT", extract_txt),
    ".md": ("Markdown", extract_markdown),
    ".markdown": ("Markdown", extract_markdown),
    ".docx": ("Word", extract_docx),
    ".html": ("HTML", extract_html),
    ".htm": ("HTML", extract_html),
    ".pdf": ("PDF", extract_pdf),
    ".epub": ("epub", extract_epub),
}

UNSUPPORTED = {
    ".mobi": "Amazon Kindle 格式，请用 Calibre 转换为 epub 后再处理（calibre - ebook-convert）",
    ".azw3": "Amazon Kindle 格式，请用 Calibre 转换为 epub 后再处理",
    ".azw": "Amazon Kindle 格式，请用 Calibre 转换为 epub 后再处理",
    ".doc": "旧版 Word 格式，请用 Word 打开后另存为 .docx",
    ".rtf": "富文本格式，请用 Word 打开后另存为 .docx 或 .txt",
    ".pages": "Apple Pages 格式，请在 Mac 上导出为 .docx 或 .txt",
}


def convert_file(filepath, output_dir=None):
    """转换单个文件，返回 (成功, 消息, 输出路径)"""
    path = Path(filepath)
    ext = path.suffix.lower()

    if ext in UNSUPPORTED:
        return False, UNSUPPORTED[ext], None

    if ext not in HANDLERS:
        return False, f"不支持的格式: {ext}", None

    label, handler = HANDLERS[ext]
    result = handler(str(path))

    # 解析返回值
    error_msg = None
    if isinstance(result, tuple):
        text, error_msg = result

    text = result if not isinstance(result, tuple) else result[0]

    if text is None:
        msg = error_msg or f"无法提取文字（文件可能损坏或加密）"
        return False, msg, None

    if len(text.strip()) < 50:
        return False, "提取的文字过短（<50 字符），可能不是可读文档", None

    # 确定输出路径
    if output_dir:
        out = Path(output_dir)
    else:
        out = path.parent / "converted"
    out.mkdir(parents=True, exist_ok=True)

    out_name = path.stem + ".txt"
    out_path = out / out_name

    # 避免覆盖
    counter = 1
    while out_path.exists():
        out_path = out / f"{path.stem}_{counter}.txt"
        counter += 1

    out_path.write_text(text, encoding="utf-8")
    return True, f"{label} → {out_path.name}", str(out_path)


def main():
    parser = argparse.ArgumentParser(
        description="多格式文档转纯文本工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python convert_materials.py ~/articles/              # 转换整个目录
  python convert_materials.py report.docx              # 转换单个文件
  python convert_materials.py . --recursive            # 递归搜索当前目录
  python convert_materials.py . --output ~/.writing_agent/materials/

支持的格式: TXT, Markdown, Word(.docx), HTML, PDF(文字版), epub
不支持的格式: mobi, AZW3, doc(旧版Word), pages(Apple)
        """)
    parser.add_argument("source", help="源文件或目录")
    parser.add_argument("--output", "-o", help="输出目录（默认：源目录下的 converted/）")
    parser.add_argument("--recursive", "-r", action="store_true", help="递归搜索子目录")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        print(f"错误：路径不存在 — {source}")
        sys.exit(1)

    output_dir = args.output

    # 收集文件
    files = []
    if source.is_file():
        files = [source]
    else:
        pattern = "**/*" if args.recursive else "*"
        for p in source.glob(pattern):
            if p.is_file() and not p.name.startswith("."):
                files.append(p)

    if not files:
        print("没有找到可处理的文件。")
        return

    print(f"找到 {len(files)} 个文件，开始转换…\n")

    success_count = 0
    skip_count = 0
    fail_count = 0

    for f in sorted(files):
        ok, msg, out_path = convert_file(str(f), output_dir)
        status = "✓" if ok else ("⊘" if "不支持的格式" in msg else "✗")
        if ok:
            print(f"  {status} {f.name} — {msg}")
            success_count += 1
        elif "不支持的格式" in msg:
            print(f"  {status} {f.name} — 跳过：{msg}")
            skip_count += 1
        else:
            print(f"  {status} {f.name} — 失败：{msg}")
            fail_count += 1

    print(f"\n完成：{success_count} 成功, {skip_count} 跳过, {fail_count} 失败")

    if skip_count > 0:
        print("\n跳过的文件需要手动转换。建议使用 Calibre（免费）：https://calibre-ebook.com/")


if __name__ == "__main__":
    main()
