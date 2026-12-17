"""Render bundled skill descriptions for the documentation site."""
import re

_BOX_DRAWING_CHARS = set(map(chr, range(0x2500,0x2580))) | set("▶◀▲▼")
_FENCE = re.compile(r"^(?P<fence>`{3,}|~{3,})[^\n]*\n.*?^(?P=fence)[ \t]*$", re.M|re.S)


def mdx_escape_body(body):
    def protect(match):
        code = match.group()
        if _BOX_DRAWING_CHARS.isdisjoint(code):
            return code
        return "<!-- ascii-guard-ignore -->\n" + code + "\n<!-- ascii-guard-ignore-end -->"
    return _FENCE.sub(protect,body)


def build_catalog_md_bundled(skills):
    lines = ["# Bundled skills", "",
             "The installer respects local deletions and user edits. To restore a missing skill "
             "with the Hermes CLI, use `hermes skills reset <name> --restore`.", ""]
    for skill in sorted(skills,key=lambda item:item["name"]):
        lines.extend(["## "+skill["name"], "", mdx_escape_body(skill.get("description","")), ""])
    return "\n".join(lines)
