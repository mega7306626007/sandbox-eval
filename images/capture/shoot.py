"""캡처 컨테이너 안에서 실행. 기록된 터미널 출력을 xterm.js 페이지에 재생해 PNG로 찍는다.
사용: python3 shoot.py <in.json> <out_dir>
"""
import json
import math
import os
import re
import sys
import unicodedata

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)")


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in ANSI.sub("", s))


def fit(output, max_lines):
    """긴 출력은 앞뒤만 남기고 가운데를 접는다."""
    lines = output.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").split("\n") if output.strip() else []
    if len(lines) > max_lines:
        k = (max_lines - 1) // 2
        cut = len(lines) - 2 * k
        lines = lines[:k] + [f"\x1b[0m\x1b[2m… {cut}줄 생략 …\x1b[0m"] + lines[-k:]
    return lines


def main(inp, outdir):
    with open(inp, encoding="utf-8") as f:
        d = json.load(f)
    with open(os.path.join(HERE, "presets.json"), encoding="utf-8") as f:
        p = json.load(f)[d["preset"]]
    os.makedirs(outdir, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--disable-dev-shm-usage", "--disable-gpu"])
        page = browser.new_page(viewport={"width": p["width"], "height": p["height"]},
                                device_scale_factor=p["scale"])
        page.goto("file://" + os.path.join(HERE, "terminal.html"))
        for it in d["items"]:
            prompt = f"\x1b[1;32msbx@sandbox\x1b[0m:\x1b[1;34m~\x1b[0m$ {it['cmd']}"
            tail = [f"\x1b[0m\x1b[31m✗ exit {it['exit']}\x1b[0m"] if it["exit"] else []
            lines = [prompt] + fit(it["output"], p["maxRows"] - 1 - len(tail)) + tail
            # shortcut: 줄 접기 후에도 줄바꿈으로 maxRows를 넘으면 위쪽이 밀려 사라진다. 자주 보이면 행 단위로 접도록 바꾼다.
            rows = sum(max(1, math.ceil(width(ln) / p["cols"])) for ln in lines)
            rows = max(6, min(p["maxRows"], rows))
            page.evaluate("d => window.render(d)", {
                "theme": d.get("theme", "dark"), "cols": p["cols"], "rows": rows, "fontSize": p["fontSize"],
                "text": "\x1b[?25l" + "\r\n".join(lines),
            })
            page.screenshot(path=os.path.join(outdir, f"{it['n']:02d}-{it['id']}.{d['preset']}.png"))
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
