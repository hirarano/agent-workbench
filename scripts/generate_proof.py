"""Generate proof images for the Xiaomi MiMo application form.

Outputs (under ./proof):
  - proof-01-dashboard.png      Full dashboard view
  - proof-02-trace-detail.png   Step output panel after clicking a step
  - proof-03-terminal-run.png   Rendered terminal output of an agent run
  - proof-04-tests-pass.png     Rendered terminal output of pytest -v

Run:
  python3 -m http.server 4173 &       # serve the project root
  python3 scripts/generate_proof.py
"""

from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PROOF_DIR = ROOT / "proof"
DASHBOARD_URL = "http://localhost:4173/web/"


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_terminal(text: str, output: Path, title: str) -> None:
    width, padding, line_height = 1280, 36, 22
    font = _font(15)
    title_font = _font(13, bold=True)

    lines: list[tuple[str, str]] = []
    for raw in text.splitlines() or [""]:
        wrapped = textwrap.wrap(raw, width=140) or [""]
        for chunk in wrapped:
            color = "#bbf7d0" if chunk.startswith("$") else "#e2e8f0"
            if chunk.lstrip().startswith(("FAILED", "Error", "Traceback")):
                color = "#fb7185"
            elif "passed" in chunk or '"ok": true' in chunk or "PASS" in chunk:
                color = "#86efac"
            elif chunk.lstrip().startswith(">"):
                color = "#7dd3fc"
            lines.append((chunk, color))

    height = padding * 2 + 48 + len(lines) * line_height
    image = Image.new("RGB", (width, height), "#020617")
    draw = ImageDraw.Draw(image)

    # title bar
    draw.rectangle([(0, 0), (width, 36)], fill="#0f172a")
    for i, color in enumerate(["#fb7185", "#fbbf24", "#34d399"]):
        draw.ellipse([(18 + i * 22, 12), (32 + i * 22, 26)], fill=color)
    draw.text((100, 11), title, fill="#94a3b8", font=title_font)

    y = 48 + padding
    for chunk, color in lines:
        draw.text((padding, y), chunk, fill=color, font=font)
        y += line_height

    image.save(output)
    print(f"wrote {output}")


def capture_dashboard() -> None:
    PROOF_DIR.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 1800}, device_scale_factor=2)
        page = context.new_page()
        page.goto(DASHBOARD_URL, wait_until="networkidle")
        page.wait_for_selector("#timeline .timeline-item", timeout=8000)

        page.screenshot(path=str(PROOF_DIR / "proof-01-dashboard.png"), full_page=True)
        print("wrote", PROOF_DIR / "proof-01-dashboard.png")

        # click a step to show detail (write_file step is typically index 4 / 5)
        buttons = page.locator("#stepTabs button")
        target_index = min(buttons.count() - 1, 4)
        buttons.nth(target_index).click()
        page.wait_for_timeout(200)
        page.locator("#artifacts").scroll_into_view_if_needed()
        page.locator("#artifacts").screenshot(path=str(PROOF_DIR / "proof-02-trace-detail.png"))
        print("wrote", PROOF_DIR / "proof-02-trace-detail.png")
        browser.close()


def capture_terminal_run() -> None:
    cmd_setup = ["bash", "-lc", "rm -rf .scratch && cp -r examples/checkout .scratch"]
    subprocess.run(cmd_setup, cwd=ROOT, check=True)

    cmd = [
        "python3", "-m", "agentops.cli", "run",
        "--scenario", "Refactor duplicated coupon validation across web and API checkout layers",
        "--workspace", ".scratch",
        "--runs-dir", "runs",
        "--backend", "dryrun",
    ]
    completed = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    rendered = (
        f"$ python3 -m agentops.cli run \\\n"
        f"    --scenario \"Refactor duplicated coupon validation across web and API checkout layers\" \\\n"
        f"    --workspace .scratch --runs-dir runs --backend dryrun\n\n"
        f"{completed.stdout}{completed.stderr}"
    )
    render_terminal(rendered, PROOF_DIR / "proof-03-terminal-run.png", "agentops run")


def capture_tests_pass() -> None:
    completed = subprocess.run(
        ["python3", "-m", "pytest", "-v"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    rendered = (
        "$ python3 -m pytest -v\n\n"
        f"{completed.stdout}{completed.stderr}"
    )
    render_terminal(rendered, PROOF_DIR / "proof-04-tests-pass.png", "pytest")


def main() -> None:
    PROOF_DIR.mkdir(exist_ok=True)
    capture_terminal_run()
    capture_tests_pass()
    capture_dashboard()


if __name__ == "__main__":
    main()
