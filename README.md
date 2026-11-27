# Kotoba Dojo（ことば道場）

日語單字練習器：漢字上方標假名、四選一雙向出題、間隔重複、單字簿搜尋、例句朗讀。
桌面版是 Python + tkinter，另附一個可離線使用的手機版單頁網頁。

## 功能

- **N5 860 詞 / N4 119 詞**，每條都有日文例句與中文翻譯
- 三種呈現：漢字 + 振假名、假名、中文
- 練習模式：隨機混合、日→中、中→日、打字練習、例句挖空、錯題重做
- 間隔重複（Leitner 盒）：10 分鐘 / 1 / 3 / 7 / 21 / 60 天
- 每日目標與連續天數、錯題本
- 單字簿：即時搜尋全部單字，只繪製可視範圍
- 匯出 Anki 用 CSV、學習記錄 CSV、可列印的單字簿 HTML
- 例句朗讀（Windows SAPI，偵測不到日文語音就自動隱藏按鈕）

## 桌面版

```
release/KotobaDojo/KotobaDojo.exe
```

Windows 10/11，免安裝。**必須保留整個資料夾**（`_internal` 不見就開不起來）。

## 手機版

`web/index.html` 是單一檔案，資料已內嵌，直接用手機瀏覽器開啟即可，離線可用。
進度存在瀏覽器 localStorage。

## 資料

```
data/
├── levels.json          # 級別清單，只顯示有 words.json 的
├── n5/words.json        # 860 詞
├── n5/examples.json     # 例句（key 用書寫形，如「食べる」）
├── n4/words.json        # 119 詞（首批）
└── n4/examples.json
```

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
2. 各段讀音拼起來必須等於 `kana`，否則 `tools/build_words.py` 會報錯。
3. 連濁／促音便的複合詞整詞一個讀音（`学校[がっこう]`）。
4. 近義詞給相同的 `meaningKeys`，才不會互相當干擾項。

### 重建

```bash
python tools/build_words.py     # N5 分片 → data/n5/words.json，並同步到 release
python tools/build_web.py       # 產生 web/index.html（內嵌資料）
python tools/audit_words.py     # 檢查讀音、簡體字、重複釋義
```

## 開發

```bash
python main.py                  # 直接執行
python -m PyInstaller --onedir --noconsole --name KotobaDojo main.py
```

零第三方依賴：tkinter 是標準庫，朗讀走系統 SAPI。

## 已知限制

- N4 只有首批 119 詞（目標約 1500 詞）
- 詞表與例句為自建，尚未經母語者校對；答題頁「有問題」會寫入 `data/<級別>/reports.log`

## 授權

MIT
