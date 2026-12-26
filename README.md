# CLE 克里夫蘭守護者｜專屬互動戰情系統（Meta_Brain v2.1）

專為《MLB 9局職棒勁旅對決26》CLE 純模擬排名戰打造的互動戰情儀表板與全自動情報排程系統。

## 線上戰情頁（GitHub Pages）
👉 **https://harada1982.github.io/cle-war-room/**

## 自動排程機制（GitHub Actions）
- **每 2 天例行掃描**：`0 12 */2 * *`（台灣時間每 2 天 20:00）
- **週二更新前夕偵測**：`0 10 * * 2`（台灣時間每週二 18:00，鎖定 Com2uS 17:00 更新維護公告）
- **週三更新維護後加跑**：`0 8 * * 3`（台灣時間每週三 16:00，維護後深度掃描最新改版與日韓討論）
- **手動一鍵觸發**：可隨時至 GitHub Actions → `CLE Intel & Update Radar Sync` 點擊 `Run workflow`。

## 檔案結構
- `cle_state.json`：CLE 戰情唯一真相資料檔（陣容、資源、賽季進度、22 人潛力、Meta_Brain 評分、最新情報雷達）
- `fetch_intel.py`：自動抓取 Com2uS 繁中／韓文／日文官方公告、多語 Google News RSS 與 Reddit 討論並套用 CLE 規則標記影響
- `analyze.py`：單日 Δ 增量、潛力留／洗判定與防呆紅線檢查引擎
- `build_pages.py`：自動將最新資料建置到 `docs/index.html` 與 `docs/data/cle_state.json`
- `.github/workflows/cle-intel-sync.yml`：免費雲端排程設定檔
