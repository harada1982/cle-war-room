# CLE War Room Project Rules

本專案所有 AI Agent 工作階段皆必須遵守 [.agent/rules/mlb-rivals-sync.md](.agent/rules/mlb-rivals-sync.md) 定義之永久雙向同步規則：

- **開始任務前**：先透過內建 `gdocs` / `gsheets` CLI 讀取雲端單一真相來源（`Meta_Brain.md` 與 `MLB_Rivals_CLE_DataHub`），依時間戳安全對齊本地 `cle_state.json` 與戰情頁 HTML（`docs/index.html` / `cle_war_room.html`），禁止以舊資料覆寫較新數據。
- **完成分析或修改後**：若有新戰績、潛力／庫存異動或戰術規則更新，直接原地寫回同一份 Google Docs 與 Google Sheets（保留試算表既有公式列，不建立重複檔案），確保 Gemini 端即時同步。
