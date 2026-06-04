#!/usr/bin/env python3
"""
网络搜索工具
支持多搜索源：DuckDuckGo、Bing
用法：
    python web_search.py "搜索关键词" [--num 10]
    python web_search.py --batch queries.json [--output results.json]
"""
import argparse
import json
import sys
import time
import urllib.request
from urllib.parse import quote


def search_duckduckgo(query, num=10):
    """通过 DuckDuckGo HTML 界面搜索"""
    results = []
    url = f"https://html.duckduckgo.com/html/?q={quote(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for result in soup.select(".result")[:num]:
            title_elem = result.select_one(".result__title")
            snippet_elem = result.select_one(".result__snippet")
            url_elem = result.select_one(".result__url")
            if title_elem and snippet_elem:
                results.append({
                    "title": title_elem.get_text(strip=True),
                    "snippet": snippet_elem.get_text(strip=True),
                    "url": url_elem.get_text(strip=True) if url_elem else "",
                    "source": "DuckDuckGo"
                })
    except Exception as e:
        print(f"DuckDuckGo 错误: {e}", file=sys.stderr)
    return results


def search_bing(query, num=10):
    """通过 Bing 搜索"""
    results = []
    url = f"https://www.bing.com/search?q={quote(query)}&count={num}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept": "text/html",
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for li in soup.select("li.b_algo")[:num]:
            title_elem = li.select_one("h2")
            snippet_elem = li.select_one("p")
            link_elem = li.select_one("a")
            if title_elem:
                results.append({
                    "title": title_elem.get_text(strip=True),
                    "snippet": snippet_elem.get_text(strip=True) if snippet_elem else "",
                    "url": link_elem.get("href", "") if link_elem else "",
                    "source": "Bing"
                })
    except Exception as e:
        print(f"Bing 错误: {e}", file=sys.stderr)
    return results


def search(query, num=10):
    """使用多源搜索"""
    all_results = []

    # 先尝试 DuckDuckGo
    ddgs = search_duckduckgo(query, num)
    all_results.extend(ddgs)

    # 结果少时 fallback 到 Bing
    if len(all_results) < num // 2:
        time.sleep(1)
        bing = search_bing(query, num - len(all_results))
        all_results.extend(bing)

    return all_results[:num]


def main():
    parser = argparse.ArgumentParser(description="网络搜索工具")
    parser.add_argument("query", nargs="?", help="搜索关键词")
    parser.add_argument("--num", type=int, default=10, help="结果数量")
    parser.add_argument("--batch", help="从 JSON 文件批量搜索")
    parser.add_argument("--output", "-o", help="输出 JSON 文件")
    args = parser.parse_args()

    if args.batch:
        with open(args.batch, "r", encoding="utf-8") as f:
            queries = json.load(f)
        all_results = {}
        for q in queries:
            print(f"搜索: {q}", file=sys.stderr)
            all_results[q] = search(q, args.num)
            time.sleep(1)
        output = all_results
    elif args.query:
        output = search(args.query, args.num)
    else:
        parser.print_help()
        sys.exit(1)

    json_output = json.dumps(output, ensure_ascii=False, indent=2)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(json_output)
        print(f"结果已保存到 {args.output}", file=sys.stderr)
    else:
        print(json_output)


if __name__ == "__main__":
    main()
