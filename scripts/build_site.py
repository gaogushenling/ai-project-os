"""Build localized GitHub Pages and the sitemap. Run with --check in CI."""
import argparse
from html import escape
import json
from pathlib import Path
from string import Template
from xml.etree.ElementTree import Element, SubElement, indent, tostring

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
DOCS = ROOT / "docs"
REPO = "https://github.com/gaogushenling/ai-project-os"
ORIGIN = "https://gaogushenling.github.io/ai-project-os/"
LANGS = {"zh": "中文", "en": "English", "ja": "日本語", "ru": "Русский"}
ICONS = {
    "arrow": "M4 12h16m-7-7 7 7-7 7", "out": "M6 18 18 6M7 6h11v11",
    "globe": "M2 12h20M12 2a10 10 0 1 0 .01 0M12 2a16 16 0 0 1 0 20 16 16 0 0 1 0-20Z",
    "down": "m6 9 6 6 6-6", "video": "M7 4v16l13-8Z",
    "github": "M9 19c-4 1-4-2-6-2m12 5v-3.5c0-1-.3-1.7-.8-2.2 3-.4 6.3-1.5 6.3-6.6 0-1.5-.5-2.7-1.4-3.7.2-.5.6-2-.1-4-1.6 0-3.1.8-4.2 1.6a15 15 0 0 0-5.6 0C8.1 2.8 6.6 2 5 2c-.7 2-.3 3.5-.1 4A5.4 5.4 0 0 0 3.5 9.7c0 5.1 3.3 6.2 6.3 6.6-.5.5-.8 1.2-.8 2.2V22",
}


def path(lang):
    return "" if lang == "zh" else lang + "/"


def buttons(t):
    data = json.loads((SITE / "cart.json").read_bytes())["cases"]
    diffs = {
        "baseline": ("cart.py", "return price * qty", "return price * qty"),
        "docs-only": ("notes.md", "", "Documentation only"),
        "local-change": ("cart.py", "return price * qty", "return price + qty"),
        "logic-change": ("cart.py", "return price * qty", "return price + qty"),
        "restored": ("cart.py", "return price + qty", "return price * qty"),
        "test-change": ("test_cart.py", "total(6, 3) == 18", "total(6, 3) == 19"),
    }
    assert list(diffs) == [item["case"] for item in data]
    for i, row in enumerate(data):
        file, before, after = diffs[row["case"]]
        failed = bool(row["test_exit"])
        values = "18 ≠ 19" if file == "test_cart.py" else "9 ≠ 18" if failed else "18 = 18"
        label = t["failed" if failed else "passed"]
        scene = {
            "file": file,
            "before": ("− " if before and before != after else "  ") + before,
            "after": ("+ " + after) if before != after else "  total(6, 3) == 18",
            "signal": t["changed"].replace("cart.py", file) if row["changed_files"] else t["same"],
            "failed": failed, "test": label + " · " + values,
        }
        selected = "true" if row["case"] == "local-change" else "false"
        attr = escape(json.dumps(scene, ensure_ascii=False, separators=(",", ":")))
        yield f'<button type="button" data-scene="{attr}" aria-pressed="{selected}">{t[f"option{i}"]}</button>'


def step_commands(t, summary, installed):
    cli, target = ("python -B .agents/skills/ai-project-os/scripts/aios.py", ".") if installed else (
        "python scripts/aios.py", "../notes")
    options = f"--target {target} --task LANG-1"
    relay = f"{cli} relay {options} --route verify"

    def handoff(result):
        return (f'{cli} handoff {options} --summary "{summary}" '
                f'--file docs/ai/project.json --check record_language --result {result}')

    def snippet(name, command):
        return (f'<div class="terminal"><div class="bar"><span>LANG-1</span><button type="button" '
                f'data-clip="{name}" data-done="{t["copied"]}" data-error="{t["copyError"]}">{t["copy"]}</button>'
                f'</div><pre><code id="{name}">{escape(command)}</code></pre></div>')

    t["preflight"] = snippet("check-id", relay)
    t["pending"] = snippet("start-task", handoff("pending"))
    t["relay"] = snippet("read-task", relay)
    t["writeFailed"] = snippet("report-failed", handoff("failed"))
    t["writePassed"] = snippet("report-passed", handoff("passed"))


PAGES = {"home": "", "guide": "first-handoff/", "installed": "first-handoff/skill/",
         "trial": "read-handoff/", "workbench": "workbench/"}


def reading_sample(question):
    trace = json.loads((ROOT / "examples/relay-roundtrip.json").read_bytes())
    rows = {row["step"]: row for row in trace["steps"]}
    pair = {"A": rows["local-edit"]["excerpt"], "B": rows["retested"]["excerpt"]}
    return escape(question + "\n\n" + json.dumps(pair, ensure_ascii=False, indent=2))


def sitemap():
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for section in PAGES.values():
        for lang in LANGS:
            SubElement(SubElement(root, "url"), "loc").text = ORIGIN + path(lang) + section
    indent(root, space="  ")
    return tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def render(lang, page="home"):
    suffix = "" if lang == "zh" else "_" + lang
    section = PAGES[page]
    depth = (path(lang) + section).count("/")
    prefix = "/".join([".."] * depth) or "."
    strings = json.loads((SITE / (lang + ".json")).read_bytes())
    t = {key: escape(val) for key, val in strings.items()}
    t.update({k: f'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="{v}"/></svg>' for k, v in ICONS.items()})
    t.update(lang=lang, language=LANGS[lang], locale="zh-CN" if lang == "zh" else lang,
             prefix=prefix, suffix=suffix, repo=REPO, blob=REPO + "/blob/main")
    t.update(origin=ORIGIN, defaultUrl=ORIGIN + section, canonical=ORIGIN + path(lang) + section,
             backlink=f"{prefix}/{path(lang)}index.html", walklink=f"{prefix}/{path(lang)}first-handoff/index.html")
    t["alternates"] = "\n  ".join(f'<link rel="alternate" hreflang="{k}" href="{ORIGIN}{path(k)}{section}">' for k in LANGS)

    def part(filename):
        return Template((SITE / filename).read_text(encoding="utf-8")).substitute(t)

    t["discovery"] = part("discovery.html").rstrip()
    if page == "workbench":
        if __package__:
            from . import dashboard
        else:
            import dashboard
        # Keep public links out of all CLI exports, including local demos.
        demo = dashboard.html(dashboard.demo(lang), lang)
        if demo.count("<main>") != 1 or demo.count("<style>") != 1:
            raise ValueError("Unexpected workbench template")
        demo = demo.replace("<style>", t["discovery"] + "\n<style>", 1)
        return demo.replace("<main>", "<main>" + part("workbench-nav.html"), 1)

    menu = []
    for k, name in LANGS.items():
        current = ' aria-current="page"' if k == lang else ""
        menu.append(f'<a lang="{k}"{current} href="{prefix}/{path(k)}{section}index.html">{name}</a>')
    t["switcher"] = "".join(menu)
    t["homeAnchor"] = t["backlink"] if section else ""
    if page == "trial":
        t.update(title=t["trialTitle"] + " · AI Project OS", description=t["trialDesc"],
                 sample=reading_sample(strings["trialQuestion"]))
    elif page in ("guide", "installed"):
        installed = page == "installed"
        t["kitHelp"] = ""
        if installed:
            t.update(guideTitle=t["skillTitle"], guideDesc=t["skillDesc"], prereq=t["skillPrereq"])
            t["kitHelp"] = (
                f'\n  <p>{t["skillMissing"]}<span class="viz-links">'
                f'<a class="small-link" href="{REPO}/releases/latest">{t["ziplink"]} {t["out"]}</a>'
                f'<a class="small-link" href="../index.html">{t["kitLabel"]} {t["arrow"]}</a></span></p>'
            )
        t["setupLink"] = f'{t["blob"]}/docs/getting-started{suffix}.md' + ("#project-skill" if installed else "")
        current = '<span class="location" aria-current="page">{}</span>'
        link = '<a class="location" href="{}">{}</a>'
        t["kitTab"] = link.format("../index.html", t["kitLabel"]) if installed else current.format(t["kitLabel"])
        t["skillTab"] = current.format(t["skillLabel"]) if installed else link.format("skill/index.html", t["skillLabel"])
        t.update(title=t["guideTitle"] + " · AI Project OS", description=t["guideDesc"])
        step_commands(t, strings["summary"], installed)
    else:
        t["buttons"] = "\n".join(buttons(t))
        t["comparison"] = "".join(f'<article><h3>{t[f"what{i}"]}</h3><p>{t[f"desc{i}"]}</p></article>' for i in range(4))
        labels = ["Git × 4", "Python → Node.js", "Codex Desktop → CLI"]
        t["stories"] = "".join(f'<article><span>{label}</span><h3>{t[f"case{i}"]}</h3><p>{t[f"story{i}"]}</p></article>' for i, label in enumerate(labels))
        guide = (DOCS / f"getting-started{suffix}.md").read_text(encoding="utf-8")
        t["prompt"] = escape(next(line[2:] for line in guide.splitlines()
                                  if line.startswith("> ") and "AI Project OS" in line))
        vtt = (DOCS / "site" / f"demo.{lang}.vtt").read_text(encoding="utf-8")
        t["transcriptBody"] = "<br>".join(escape(line) for line in vtt.splitlines()[1:] if line and "-->" not in line)

    t["body"] = part("guide.html" if page == "installed" else page + ".html")
    t["dialog"] = "" if section else part("dialog.html")
    if page in ("guide", "installed"):
        t["walklink"] = "#leave"
    return part("page.html")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs = {DOCS / "sitemap.xml": sitemap()}
    for lang in LANGS:
        for page, section in PAGES.items():
            outputs[DOCS / path(lang) / section / "index.html"] = render(lang, page)
    for output, html in outputs.items():
        if args.check:
            if output.read_text(encoding="utf-8") != html:
                raise SystemExit(f"Rebuild {output.relative_to(ROOT)} with python scripts/build_site.py")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(html, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
