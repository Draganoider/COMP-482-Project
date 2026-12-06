"""Build the final report's PDF from report/final/report.md with one command.

    python report/final/build_report.py            # draft: the footer names the commit
    python report/final/build_report.py --final    # the version to hand in: no draft footer

Writes report/final/build/report.html and report/final/build/report.pdf (build/ is gitignored)
and prints the page count, which the outline wants between 8 and 12.

How: the Markdown is converted to HTML with the `markdown` package (`pip install -e ".[report]"`),
styled for print, and printed to PDF by a Chromium-based browser in headless mode (Chrome, Edge
or Chromium, found automatically; pass --browser to choose one). The HTML file can also be
opened in a browser and copied into Google Docs with its formatting.

HTML comments in the Markdown (owner notes, draft markers) are not printed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "report.md"
BUILD = HERE / "build"

BROWSERS = [
    # Windows
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    # macOS
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
BROWSER_COMMANDS = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                    "microsoft-edge", "chrome", "msedge"]

CSS = """
@page { size: Letter; margin: 0.8in 0.85in 0.8in 0.85in;
        @bottom-right { content: counter(page); font: 9pt "Times New Roman", Times, serif;
                        color: #555; }
        @bottom-left { content: "FOOTER"; font: 8pt "Times New Roman", Times, serif;
                       color: #999; } }
@page :first { @bottom-right { content: none; } @bottom-left { content: none; } }
html { font: 11pt/1.35 "Times New Roman", Times, serif; color: #111; }
body { margin: 0; }
h1, h2, h3 { font-family: "Times New Roman", Times, serif; line-height: 1.2;
             break-after: avoid; }
h2 { font-size: 14pt; margin: 1.3em 0 0.45em; border-bottom: 1px solid #bbb;
     padding-bottom: 0.15em; }
h3 { font-size: 11.5pt; margin: 1.1em 0 0.35em; }
p, li { text-align: justify; hyphens: auto; }
p { margin: 0.45em 0; }
ul, ol { margin: 0.35em 0; padding-left: 1.5em; }
li { margin: 0.15em 0; }
code { font: 8.8pt Consolas, "Courier New", monospace; }
pre { font: 8.3pt/1.35 Consolas, "Courier New", monospace; background: #f5f5f5;
      border: 1px solid #ddd; padding: 0.5em 0.7em; break-inside: avoid; overflow: hidden; }
pre code { font: inherit; }
table { border-collapse: collapse; margin: 0.6em auto; font-size: 9.5pt; break-inside: avoid; }
th, td { border: 1px solid #bbb; padding: 0.22em 0.5em; vertical-align: top; text-align: left; }
th { background: #eee; }
td[align="right"], th[align="right"] { text-align: right; }
figure { margin: 0.8em 0; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 2.75in; }
figcaption { font-size: 9pt; color: #333; margin-top: 0.3em; text-align: center; }
a { color: #1a4c8b; text-decoration: none; }
.title-page { break-after: page; text-align: center; padding-top: 1.6in; }
.title-page h1 { font-size: 26pt; margin: 0 0 0.2em; border: none; }
.title-page h2 { font-size: 15pt; font-weight: normal; border: none; margin: 0 0 2em; }
.title-page p { text-align: center; }
.title-page table { margin: 2em auto; font-size: 11pt; }
"""


def find_browser(explicit: str | None) -> str:
    if explicit:
        return explicit
    for path in BROWSERS:
        if os.path.exists(path):
            return path
    for name in BROWSER_COMMANDS:
        found = shutil.which(name)
        if found:
            return found
    sys.exit("No Chrome, Edge or Chromium found; pass its path with --browser.")


def commit_label() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE,
                             capture_output=True, text=True, check=True)
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=HERE,
                               capture_output=True, text=True, check=True).stdout.strip()
        return out.stdout.strip() + (" + uncommitted changes" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown commit"


def to_html(markdown_text: str, footer: str) -> str:
    try:
        import markdown
    except ImportError:
        sys.exit('The "markdown" package is missing: pip install -e ".[report]"')
    body = markdown.markdown(
        markdown_text, extensions=["tables", "fenced_code", "md_in_html", "sane_lists"])
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)

    # A paragraph holding only an image becomes a numbered figure with its alt text as caption.
    count = 0

    def figure(match: re.Match) -> str:
        nonlocal count
        count += 1
        src, alt = match.group("src"), match.group("alt")
        return (f'<figure><img src="{src}" alt="{alt}"><figcaption><b>Figure {count}.</b> '
                f"{alt}</figcaption></figure>")

    body = re.sub(r'<p><img alt="(?P<alt>[^"]*)" src="(?P<src>[^"]*)"\s*/?></p>', figure, body)
    css = CSS.replace("FOOTER", footer.replace('"', "'"))
    base = HERE.as_uri() + "/"
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<base href="{base}"><title>Wildfire Evacuation Planner</title>'
            f"<style>{css}</style></head><body>\n{body}\n</body></html>\n")


def page_count(pdf: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page(?!s)", pdf.read_bytes()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--final", action="store_true", help="no draft footer")
    parser.add_argument("--browser", help="path to Chrome, Edge or Chromium")
    args = parser.parse_args()

    footer = "" if args.final else (
        f"Draft built {dt.date.today().isoformat()} from {commit_label()}")
    BUILD.mkdir(exist_ok=True)
    html_path, pdf_path = BUILD / "report.html", BUILD / "report.pdf"
    html_path.write_text(to_html(SOURCE.read_text(encoding="utf-8"), footer),
                         encoding="utf-8", newline="\n")

    browser = find_browser(args.browser)
    pdf_path.unlink(missing_ok=True)
    # A profile of its own, so a browser window that is already open doesn't take the job.
    subprocess.run(
        [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
         f"--user-data-dir={BUILD / 'browser-profile'}", "--allow-file-access-from-files",
         f"--print-to-pdf={pdf_path}", html_path.as_uri()],
        check=True, capture_output=True, timeout=180)
    # On Windows the browser's launcher returns before the PDF is written: wait for it to settle.
    size, deadline = -1, time.monotonic() + 120
    while time.monotonic() < deadline:
        current = pdf_path.stat().st_size if pdf_path.exists() else -1
        if current > 0 and current == size:
            break
        size = current
        time.sleep(1)
    else:
        sys.exit(f"{browser} did not write {pdf_path}")

    pages = page_count(pdf_path)
    print(f"Wrote {html_path.relative_to(HERE.parents[1])}")
    print(f"Wrote {pdf_path.relative_to(HERE.parents[1])}: {pages} pages")
    if not 8 <= pages <= 12:
        print("Warning: the outline asks for 8 to 12 pages.")


if __name__ == "__main__":
    main()
