#!/usr/bin/env python3
"""Build GitHub Pages site (docs/index.html + docs/data/cle_state.json)
from war_room_template.html and cle_state.json.
"""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATE_PATH = BASE_DIR / "cle_state.json"
TEMPLATE_PATH = BASE_DIR / "war_room_template.html"
DOCS_DIR = BASE_DIR / "docs"
DOCS_DATA_DIR = DOCS_DIR / "data"
DOCS_INDEX = DOCS_DIR / "index.html"

STANDALONE_THEME_CSS = """
  <style id="standalone-theme">
    :root {
      --background: #f8fafc;
      --content: #f1f5f9;
      --card: #ffffff;
      --sidebar: #f8fafc;
      --border: #e2e8f0;
      --card-border: #e2e8f0;
      --foreground: #0f172a;
      --muted-foreground: #475569;
      --placeholder: #94a3b8;
      --code-foreground: #0f172a;
      --primary: #1d4ed8;
      --primary-foreground: #ffffff;
      --secondary: #f1f5f9;
      --secondary-foreground: #0f172a;
      --accent: #dbeafe;
      --link: #1d4ed8;
      --success: #15803d;
      --warning: #b45309;
      --error: #dc2626;
      --chart-1: #2563eb;
      --chart-2: #0d9488;
      --chart-3: #d97706;
      --chart-4: #ea580c;
      --chart-5: #dc2626;
      --chart-6: #0284c7;
    }
    html.dark {
      --background: #0b1120;
      --content: #111827;
      --card: #161f33;
      --sidebar: #0f172a;
      --border: #24324a;
      --card-border: #24324a;
      --foreground: #f1f5f9;
      --muted-foreground: #94a3b8;
      --placeholder: #64748b;
      --code-foreground: #e2e8f0;
      --primary: #3b82f6;
      --primary-foreground: #ffffff;
      --secondary: #1e293b;
      --secondary-foreground: #f1f5f9;
      --accent: #1e3a5f;
      --link: #60a5fa;
      --success: #22c55e;
      --warning: #f59e0b;
      --error: #f87171;
      --chart-1: #60a5fa;
      --chart-2: #2dd4bf;
      --chart-3: #fbbf24;
      --chart-4: #fb923c;
      --chart-5: #f87171;
      --chart-6: #38bdf8;
    }
  </style>
  <script>
    (function () {
      const saved = localStorage.getItem("cle_theme");
      const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      if (saved === "dark" || (!saved && prefersDark)) {
        document.documentElement.classList.add("dark");
      }
      window.toggleThemeMode = function () {
        const isDark = document.documentElement.classList.toggle("dark");
        localStorage.setItem("cle_theme", isDark ? "dark" : "light");
      };
    })();
  </script>
"""

LIVE_FETCH_SNIPPET = """
// Live sync intel & newer snapshots on GitHub Pages
async function syncLiveStateFromPages(force = false) {
  try {
    const res = await fetch("./data/cle_state.json?t=" + Date.now(), { cache: "reload" });
    if (!res.ok) {
      if (force) showToast("雲端資料讀取失敗，請稍後再試");
      return;
    }
    const remote = await res.json();
    if (!remote) return;
    const curSeason = state.meta?.currentSeason || 140;
    const remSeason = remote.meta?.currentSeason || 140;
    const curGames = state.season140History?.[state.season140History.length - 1]?.games || 0;
    const remGames = remote.season140History?.[remote.season140History.length - 1]?.games || 0;
    const curDate = state.meta?.updatedAt || "";
    const remDate = remote.meta?.updatedAt || "";
    const curVer = state.meta?.version || "";
    const remVer = remote.meta?.version || "";
    if (force || remSeason > curSeason || remDate > curDate || remVer !== curVer || (remSeason === curSeason && remGames > curGames)) {
      state = remote;
      saveState();
      render();
      if (force) {
        const last = state.season140History?.[state.season140History.length - 1];
        showToast(`已強制同步雲端最新資料：${state.meta.seasonLabel || ""} ${last?.label || ""}（${state.meta.updatedAt} · ${state.meta.version}）`);
      }
      return;
    }
    if (remote.intel) {
      const curSync = state.intel?.lastSyncAt || "";
      const remSync = remote.intel.lastSyncAt || "";
      if (!state.intel || remSync >= curSync) {
        state.intel = remote.intel;
        saveState();
        render();
      }
    }
  } catch (e) {
    if (force) showToast("同步失敗：" + e.message);
  }
}
window.forceSyncFromCloud = () => syncLiveStateFromPages(true);
syncLiveStateFromPages(false);
"""


def inject_state(html_text: str, state_json: str) -> str:
    start_marker = "/*__CLE_STATE_START__*/"
    end_marker = "/*__CLE_STATE_END__*/"
    if start_marker not in html_text or end_marker not in html_text:
        raise ValueError("State markers missing from template")
    before = html_text.split(start_marker, 1)[0]
    after = html_text.split(end_marker, 1)[1]
    return f"{before}{start_marker}\nconst INITIAL_STATE = {state_json};\n{end_marker}{after}"


def build_all(artifact_path: Path | None = None) -> None:
    state_obj = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    state_json = json.dumps(state_obj, ensure_ascii=False, indent=2)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    synced = inject_state(template, state_json)

    # 1. Update local artifact copy if requested (keeps Antigravity host theme tokens pure)
    if artifact_path and artifact_path.exists():
        artifact_path.write_text(synced, encoding="utf-8")

    # 2. Build GitHub Pages docs/index.html + docs/data/cle_state.json
    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DATA_DIR / "cle_state.json").write_text(state_json + "\n", encoding="utf-8")

    pages_html = synced.replace(
        "https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js",
        "https://cdn.tailwindcss.com",
    )
    pages_html = pages_html.replace("</head>", STANDALONE_THEME_CSS + "\n</head>", 1)
    pages_html = pages_html.replace(
        '<button type="button" onclick="exportMarkdown()" class="btn-secondary text-xs">',
        '<button type="button" onclick="forceSyncFromCloud()" class="btn-secondary text-xs">🔄 強制同步最新</button>\n        <button type="button" onclick="toggleThemeMode()" class="btn-secondary text-xs">深／淺色</button>\n        <button type="button" onclick="exportMarkdown()" class="btn-secondary text-xs">',
        1,
    )
    pages_html = pages_html.replace("render();\n  </script>", "render();\n" + LIVE_FETCH_SNIPPET + "\n  </script>", 1)
    DOCS_INDEX.write_text(pages_html, encoding="utf-8")
    print(f"Built {DOCS_INDEX} and {DOCS_DATA_DIR / 'cle_state.json'}")


if __name__ == "__main__":
    build_all()
