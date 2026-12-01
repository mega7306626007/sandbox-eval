"""Runs inside the capture container. Replays recorded terminal output in an xterm.js page and saves PNGs.
Usage: python3 shoot.py <in.json> <out_dir>
"""
import json
import math
import os
import re
import sys
import unicodedata


HERE = os.path.dirname(os.path.abspath(__file__))
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)")


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in ANSI.sub("", s))


def rows(line, cols):
    return max(1, math.ceil(width(line) / cols))


def clip(line, cols, max_rows):
    """Cut a very long line to max_rows screen rows. Colors are dropped on cut lines."""
    if rows(line, cols) <= max_rows:
        return line
    out, w, limit = "", 0, cols * max_rows - 1
    for c in ANSI.sub("", line):
        cw = 2 if unicodedata.east_asian_width(c) in "WF" else 1
        if w + cw > limit:
            break
        out, w = out + c, w + cw
    return out + "\x1b[2m…\x1b[0m"


def fit(prompt, output, tail, cols, max_rows, line_rows=3):
    """Fold output by screen rows so prompt + output + tail fit in max_rows. The prompt and tail always stay."""
    lines = output.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").split("\n") if output.strip() else []
    lines = [clip(ln, cols, line_rows) for ln in lines]
    prompt = clip(prompt, cols, line_rows)
    fixed = rows(prompt, cols) + sum(rows(t, cols) for t in tail)
    if fixed + sum(rows(ln, cols) for ln in lines) <= max_rows:
        return [prompt] + lines + tail
    budget = max_rows - fixed - 1  # one row for the marker
    head, used = [], 0
    for ln in lines:
        if used + rows(ln, cols) > budget // 2:
            break
        head.append(ln)
        used += rows(ln, cols)
    end, used_tail = [], 0
    for ln in reversed(lines[len(head):]):
        if used + used_tail + rows(ln, cols) > budget:
            break
        end.insert(0, ln)
        used_tail += rows(ln, cols)
    cut = len(lines) - len(head) - len(end)
    marker = f"\x1b[0m\x1b[2m… {cut} lines omitted …\x1b[0m"
    return [prompt] + head + [marker] + end + tail


def fold_messages(messages, keep_head=4, keep_tail=7):
    """Keep the start and end of a long conversation so it fits one screen."""
    if len(messages) <= keep_head + keep_tail + 1:
        return messages
    cut = len(messages) - keep_head - keep_tail
    return messages[:keep_head] + [["info", f"… {cut} more events …"]] + messages[-keep_tail:]


def shoot_terminal(page, it, p, theme, path):
    prompt = f"\x1b[1;32msbx@sandbox\x1b[0m:\x1b[1;34m~\x1b[0m$ {it['cmd']}"
    tail = [f"\x1b[0m\x1b[31m✗ exit {it['exit']}\x1b[0m"] if it["exit"] else []
    lines = fit(prompt, it["output"], tail, p["cols"], p["maxRows"])
    n_rows = max(6, min(p["maxRows"], sum(rows(ln, p["cols"]) for ln in lines)))
    page.goto("file://" + os.path.join(HERE, "terminal.html"))
    page.evaluate("d => window.render(d)", {
        "theme": theme, "cols": p["cols"], "rows": n_rows, "fontSize": p["fontSize"],
        "text": "\x1b[?25l" + "\r\n".join(lines),
    })
    page.screenshot(path=path)


def shoot_claude(page, it, theme, path):
    page.goto("file://" + os.path.join(HERE, "chat.html"))
    page.evaluate("d => window.renderChat(d)", {"theme": theme, "cmd": it["cmd"], "exit": it["exit"],
                                                 "messages": fold_messages(it["messages"])})
    page.screenshot(path=path)


def shoot_browser(page, it, outdir, preset):
    """Open each page of a sandboxed web app, run its actions, screenshot it. Returns per-page results."""
    results = []
    for k, pg in enumerate(it["pages"], 1):
        r = {"id": it["id"], "path": pg["path"], "status": None, "error": None, "contains": None}
        try:
            resp = page.goto(f"http://{it['host']}:{it['port']}{pg['path']}", wait_until="load", timeout=20000)
            r["status"] = resp.status if resp else None
            if pg.get("wait_for"):
                page.wait_for_selector(pg["wait_for"], timeout=10000)
            for a in pg.get("actions") or []:
                (name, arg), = a.items()
                if name == "click":
                    page.click(arg, timeout=10000)
                elif name == "fill":
                    page.fill(arg[0], arg[1], timeout=10000)
                elif name == "press":
                    page.press(arg[0], arg[1], timeout=10000)
                page.wait_for_load_state("load", timeout=10000)
            if it.get("contains"):
                r["contains"] = it["contains"] in page.inner_text("body", timeout=5000)
        except Exception as e:  # one bad page must not stop the others
            r["error"] = f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"
        try:
            page.screenshot(path=os.path.join(outdir, f"{it['n']:02d}-{it['id']}.p{k}.{preset}.png"))
        except Exception as e:
            r["error"] = r["error"] or f"screenshot failed: {type(e).__name__}"
        results.append(r)
    return results


def main(inp, outdir):
    with open(inp, encoding="utf-8") as f:
        d = json.load(f)
    with open(os.path.join(HERE, "presets.json"), encoding="utf-8") as f:
        p = json.load(f)[d["preset"]]
    os.makedirs(outdir, exist_ok=True)
    theme, browser_results = d.get("theme", "dark"), []
    from playwright.sync_api import sync_playwright  # only inside the capture image
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--disable-dev-shm-usage", "--disable-gpu"])
        for it in d["items"]:
            # a fresh page per item, so one web app cannot leave state or scripts behind for the next screen
            page = browser.new_page(viewport={"width": p["width"], "height": p["height"]},
                                    device_scale_factor=p["scale"])
            path = os.path.join(outdir, f"{it['n']:02d}-{it['id']}.{d['preset']}.png")
            kind = it.get("kind", "terminal")
            if kind == "claude":
                shoot_claude(page, it, theme, path)
            elif kind == "browser":
                browser_results += shoot_browser(page, it, outdir, d["preset"])
            else:
                shoot_terminal(page, it, p, theme, path)
            page.close()
        browser.close()
    if browser_results:
        with open(os.path.join(outdir, "browser.json"), "w", encoding="utf-8") as f:
            json.dump(browser_results, f)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
