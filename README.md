# Kotoba Dojo（ことば道場）

日語單字練習器：漢字上方標假名、四選一雙向出題、間隔重複、聽寫、單字簿搜尋篩選、例句朗讀。
桌面版是 Python + tkinter，另附一個可離線使用的手機版單頁網頁。

## 功能

- **N5 860 詞 / N4 119 詞**，每條都有日文例句與中文翻譯
- 三種呈現：漢字 + 振假名、假名、中文
- 練習模式：隨機混合、日→中、中→日、打字練習、例句挖空、**聽寫**、**填充選擇（JLPT 文法填空）**、錯題重做
- 間隔重複（Leitner 盒）：10 分鐘 / 1 / 3 / 7 / 21 / 60 天
- 每日目標與連續天數、錯題本
- 單字簿：即時搜尋、詞性與錯題篩選，只繪製可視範圍（860 詞不卡）
- 音檔朗讀：單字、例句、**答完自動朗讀生字／例句（可分別開關）**、聽寫可重聽
- **語速連續可調**（0.5x–1.5x），設定面板可試聽
- **JLPT N5 文法題庫**：三種題型共 284 題——單句填空（225）、句子排序 ★（30）、文章填空（29），附解說（自建，非官方試題）
- **不認識／跳過**：一鍵加入錯題本
- 單字簿依熟練度（未學／生疏／熟悉／精通）篩選
- 匯入自訂詞表（JSON / CSV / 純文字）
- 進度備份／還原（zip）
- 匯出 Anki 用 CSV

> 已移除：即時系統朗讀（SAPI）、學習記錄 CSV、單字簿 HTML 匯出。

## 桌面版

下載：https://github.com/alanchan20121201-prog/kotoba-dojo/releases/latest

解壓後執行 `KotobaDojo/KotobaDojo.exe`。Windows 10/11，免安裝。**必須保留整個資料夾**（`_internal` 不見就開不起來）。zip 已內嵌完整 N5 語音包（1720 個 MP3）。

## 手機版

`docs/index.html` 是內嵌資料的單一檔案，直接用手機瀏覽器開啟即可，離線可用。
進度存在瀏覽器 localStorage。也可直接用 GitHub Pages 開啟。

## 資料

```
data/
├── levels.json            # 級別清單，只顯示有 words.json 的
├── n5/
│   ├── words.json         # 860 詞
│   ├── examples.json      # 例句（key 用書寫形，如「食べる」）
│   ├── audio/             # 選用語音包：w0001.mp3 / w0001_ex.mp3
│   └── progress.json      # 執行時產生
├── n4/                    # 119 詞（首批），結構同上
├── grammar/
│   ├── n5.json            # 單句填空 225 題
│   ├── n5_order.json      # 句子排序 30 題
│   └── n5_reading.json    # 文章填空 15 篇 / 29 空
│   └── n4.json            # 預留
└── custom/                # 匯入自訂詞表後產生
```

### 文法題庫格式

```json
{
  "level": "n5",
  "points": [
    {
      "id": "n5-g01",
      "pattern": "〜は〜です",
      "meaning": "～是～",
      "explanation": "「は」提示主題，讀作 wa。",
      "questions": [
        {"sentence": "わたし＿学生です。", "options": ["は","が","を","に"], "answer": 0, "note": "主題用 は"}
      ]
    }
  ]
}
```

> 題庫為自建整理，參考 JLPT N5 常見語法點，非官方試題。

語音包是**選用**的：把 `audio/` 資料夾放進級別目錄就有聲音；沒有也不影響任何功能，只是不顯示朗讀按鈕、聽寫模式會提示先下載語音包。

### 詞表格式

```json
{
  "id": "w0001",
  "display": "学校[がっこう]",
  "kana": "がっこう",
  "meaning": "學校",
  "meaningKeys": ["學校"],
  "pos": "名詞"
}
```

規則：

1. `display` 用 `漢字[讀音]`，方括號只掛漢字，送假名寫在外面（`食[た]べる`）。
2. 各段讀音拼起來必須等於 `kana`，否則程式啟動時會報錯。
3. 連濁／促音便的複合詞整詞一個讀音（`学校[がっこう]`）。
4. 近義詞給相同的 `meaningKeys`，才不會互相當干擾項。

自訂詞表可為：

- JSON：`{"words": [...], "examples": {...}}`
- CSV：`display,kana,meaning,pos`（可省略表頭；也接受中文表頭）
- 純文字：每行 `食[た]べる<TAB>吃`

### 重建

```bash
python tools/build_web.py       # 產生 docs/index.html（內嵌詞表）
python tools/build_audio.py --level n5   # 需要本機 VOICEVOX Engine
python tools/audit_words.py     # 檢查讀音、簡體字、重複釋義
```

## 開發

```bash
python main.py
python -m PyInstaller --onedir --noconsole --name KotobaDojo main.py
```

零第三方依賴：tkinter 是標準庫，MP3 播放走 Windows 內建 MCI（`winmm`）。

## 已知限制

- N4 只有首批 119 詞（目標約 1500 詞）
- 詞表與例句為自建，尚未經母語者校對；答題頁「有問題」會寫入 `data/<級別>/reports.log`
- 語音包較大，建議以 zip 下載後解壓到 `data/<級別>/audio/`

## 語音

例句與單詞的發音由 **VOICEVOX** 的 No.7（アナウンス）生成，經 EQ 與響度正規化（−16 LUFS）處理後以 64 kbps / 24 kHz MP3 發布。

> 音声：VOICEVOX:No.7

VOICEVOX 及其音源的使用請遵循各角色條款：https://voicevox.hiroshiba.jp/

## 授權

程式碼 MIT。詞表與例句為本專案自建。語音檔依上述 VOICEVOX 條款使用。
