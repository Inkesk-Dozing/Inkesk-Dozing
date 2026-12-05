import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

TOKEN = os.environ.get("PAT_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
OUT_PATH = os.environ.get("OUT_PATH", "Assets/top-languages.svg")

LANG_COLORS = {
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "Python": "#3572A5",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Dart": "#00B4AB",
    "Rust": "#dea584",
    "Go": "#00ADD8",
    "Java": "#b07219",
    "C++": "#f34b7d",
    "C": "#555555",
    "Shell": "#89e051",
    "Kotlin": "#A97BFF",
    "Swift": "#F05138",
    "Dockerfile": "#384d54",
    "Makefile": "#427819",
    "CMake": "#DA3434",
}


def gh_get(url):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"token {TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "doss-metrics-gen",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8")), resp.headers


def fetch_all_repos():
    repos = []
    page = 1
    use_public_fallback = not bool(os.environ.get("PAT_TOKEN"))
    while True:
        if use_public_fallback:
            url = f"https://api.github.com/users/inkesk-dozing/repos?per_page=100&page={page}"
        else:
            url = f"https://api.github.com/user/repos?per_page=100&page={page}&affiliation=owner,collaborator,organization_member"
        try:
            data, _ = gh_get(url)
        except Exception:
            if not use_public_fallback:
                use_public_fallback = True
                page = 1
                repos = []
                continue
            raise
        if not data:
            break
        repos.extend(data)
        if len(data) < 100:
            break
        page += 1
    return [r["full_name"] for r in repos if not r.get("archived") and not r.get("fork")]


def fetch_repo_langs(full_name):
    try:
        data, _ = gh_get(f"https://api.github.com/repos/{full_name}/languages")
        return data
    except Exception:
        return {}


def main():
    repo_names = fetch_all_repos()
    totals = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futures = [ex.submit(fetch_repo_langs, r) for r in repo_names]
        for fut in as_completed(futures):
            for lang, byte_count in fut.result().items():
                totals[lang] = totals.get(lang, 0) + byte_count

    grand_total = sum(totals.values()) or 1
    top6 = sorted(totals.items(), key=lambda x: x[1], reverse=True)[:6]

    bar_w = 445
    bar_x = 25
    bar_y = 55
    bar_segs = []
    cur_x = bar_x
    top_sum = sum(v for _, v in top6) or 1
    for lang, val in top6:
        w = (val / top_sum) * bar_w
        color = LANG_COLORS.get(lang, "#8b949e")
        bar_segs.append(f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{w:.2f}" height="8" fill="{color}" />')
        cur_x += w

    items_svg = []
    for idx, (lang, val) in enumerate(top6):
        pct = (val / grand_total) * 100
        color = LANG_COLORS.get(lang, "#8b949e")
        col = idx % 2
        row = idx // 2
        x = 25 + col * 230
        y = 92 + row * 28
        items_svg.append(
            f'<circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{color}" />'
            f'<text x="{x + 18}" y="{y}" fill="#ffffff" font-family="Segoe UI, Ubuntu, sans-serif" font-size="13" font-weight="500">{lang} {pct:.2f}%</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="495" height="190" viewBox="0 0 495 190" fill="none">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#000000"/>
      <stop offset="100%" stop-color="#441350"/>
    </linearGradient>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="8" rx="4"/>
    </clipPath>
  </defs>
  <rect width="495" height="190" rx="6" fill="url(#bgGrad)"/>
  <text x="25" y="34" fill="#c56a90" font-family="Segoe UI, Ubuntu, sans-serif" font-size="18" font-weight="700">Most Used Languages</text>
  <g clip-path="url(#barClip)">
    {"".join(bar_segs)}
  </g>
  {"".join(items_svg)}
</svg>'''

    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Generated {OUT_PATH} across {len(repo_names)} repos. Top 6:", [(k, round(v / grand_total * 100, 2)) for k, v in top6])


if __name__ == "__main__":
    main()
