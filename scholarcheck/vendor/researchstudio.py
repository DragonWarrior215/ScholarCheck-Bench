# Extracted from ResearchStudio/ResearchStudio-Idea/skills/paper_search/scripts/postprocess.py @ e3ac27a1b0f96395d9ba4d9d4fc1bec5c5852df8
# Modified module: selected functions only, reduced imports. See licenses/.
import re

def title_norm(t) -> str:
    return " ".join("".join(c.lower() if c.isalnum() else " " for c in (t or "")).split())


def norm_doi(d) -> str:
    d = (d or "").strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi.org/", "doi:"):
        if d.startswith(prefix):
            d = d[len(prefix):]
    return d


def norm_arxiv(a) -> str:
    a = (a or "").strip().lower()
    a = re.sub(r"^(arxiv:)", "", a)
    return re.sub(r"v\d+$", "", a)
