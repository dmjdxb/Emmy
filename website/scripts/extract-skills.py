"""Canonical source attribution and taxonomy for the skills catalog."""
from urllib.parse import quote, urlsplit


def _source_url(source, identifier, extra):
    for key in ("detail_url", "source_url"):
        url = extra.get(key)
        if url and urlsplit(url).scheme in {"http", "https"} and urlsplit(url).hostname:
            return url
    name = identifier.removeprefix(source + "/").strip("/")
    if not name or any(x in {"", ".", ".."} for x in name.split("/")):
        return ""
    name = quote(name)
    if source == "github" and "/" in name:
        parts = name.split("/", 2)
        repo = "https://github.com/" + "/".join(parts[:2])
        return repo + ("/tree/main/" + parts[2] if len(parts) == 3 else "")
    roots = {"clawhub": "https://clawhub.ai/skills/", "lobehub": "https://lobehub.com/agent/",
             "skills.sh": "https://skills.sh/"}
    return roots[source] + name if source in roots else ""


def _guess_category(tags):
    aliases = {"machine-learning":"mlops","crypto":"blockchain","cybersecurity":"security"}
    categories = {"devops","mlops","blockchain","security","research","productivity",
                  "design","development","data","testing","science","writing"}
    for tag in tags:
        tag = tag.lower().strip()
        key = aliases.get(tag,tag)
        if key in categories:
            return key
    return "uncategorized"
