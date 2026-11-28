# Kotoba Dojo（ことば道場）设计方案 v0.2

> 定位：离线日语 N5 单词双选题练习器。汉字为主显示、汉字上方标假名（ruby）。
> 题库不预存，每道题在点击「下一题」时实时生成。

---

## 1. 范围（已收窄）

只做两件事，不做文法、不做阅读、不做听力：

| 题型 | 题干（带 ruby） | 选项 | 正确答案 |
|---|---|---|---|
| `jp2zh` | 学(がく)校(こう) | 4 个中文释义 | 1 个 |
| `zh2jp` | 学校 | 4 个日文词（纯汉字） | 1 个 |

每题答完揭示：汉字 + ruby + 假名 + 释义。

---

## 2. 显示规范：ruby 怎么标、怎么画

### 2.1 存储格式（唯一权威字段是 `display`）

```
"学[がく]校[こう]"       → 学(がく) 校(こう)
"食[た]べる"            → 食(た) べる     （送假名不进括号）
"今日[きょう]"          → 今日(きょう)    （熟字训：整个词块一个读音）
"朝[あさ]ご飯[はん]"     → 朝(あさ) ご 飯(はん)
```

规则：
- 方括号挂在**它前面那一段里的汉字**上，一段一个读音。
- 段内可以混排，**方括号只覆盖汉字部分**，前后假名自动当送假名：`"朝[あさ]ご飯[はん]"` → 朝(あさ) ご 飯(はん)。解析时按汉字区间拆分，别用「整段一个读音」的简单实现。
- 括号外的假名是送假名，不标 ruby，正常大字显示。
- `kana` 字段用于交叉校验：把各段读音按顺序拼起来必须等于 `kana`，否则加载报错。这一条能自动抓出所有手写错误。

**注意 `学校` 这类词**：连浊/促音便导致逐字读音拼不出整词（がく+こう ≠ がっこう），必须整词一个读音 `"学校[がっこう]"`。校验会强制你选对分组方式——这正是它存在的意义。

### 2.2 渲染：必须用 Canvas，不要用两个 Label 叠

tkinter 的 Label 无法保证上下对齐。做法：

```
每个段 = 一个 token
tokenWidth = max(measure(汉字), measure(假名))     # 假名窄于汉字时按汉字算
假名居中画在 token 上方，汉字画在下方基线上
整行总宽 = Σ tokenWidth，整体水平居中
```

Canvas 高度 ≈ 假名行 14px + 间距 3px + 汉字行 30px。

字体：日文 `Yu Gothic UI`，中文 `Microsoft YaHei UI`，各自单独 font 对象，不要混用（否则「学」会按中文字形渲染，看着别扭）。

### 2.3 选项里要不要 ruby

**v1 不带。** 4 个选项都带 ruby 会让按钮高度不一、互相挤压，而且 `zh2jp` 的选项本来就不该提示读音。
ruby 只出现在题干和答后揭示区。

---

## 3. 数据模型

### 3.1 `data/words_n5.json`

```json
{
  "version": 2,
  "level": "N5",
  "words": [
    {
      "id": "w0001",
      "display": "学[がく]校[こう]",
      "kana": "がっこう",
      "meaning": "学校",
      "meaningKeys": ["学校"],
      "pos": "名词",
      "tags": ["场所"]
    }
  ]
}
```

字段说明：

| 字段 | 作用 |
|---|---|
| `display` | ruby 标记串，界面渲染的唯一来源 |
| `kana` | 整词假名，用于校验 `display` 拼接是否正确 |
| `meaning` | 中文释义，展示给用户 |
| `meaningKeys` | 归一化义项，**判重和过滤干扰项靠它** |
| `pos` | 词性，用于优先抽同词性干扰项 |
| `tags` | 分类，将来做主题练习用，v1 可留空 |

运行时派生（不落盘）：
- `written` —— 去掉方括号的完整书写形（含送假名），如 `朝ご飯`。**选项文字和判重都用它**，不要用纯汉字串（否则 `朝ご飯` 和 `朝飯` 会被当成重复）。
- `segments` —— token 数组 `[(文字, 读音或 None), ...]`，交给 Canvas 绘制。

### 3.2 三条硬规则（违反会破坏「只有一个正确答案」）

1. **同音异义**：题干永远显示汉字，不显示纯假名。纯假名词（これ/それ）标 `noKanji`，不进 `jp2zh`。
2. **近义词**：`meaningKeys` 有交集的词，不能互相当干扰项。先生(老师) / 教師(老师) 必须共享 `["老师"]`。
3. **一词多义**：一条记录只放一个义项，多义词拆成多条不同 id（`w0321a` 挂「挂」、`w0321b` 挂「打电话」）。

### 3.3 `data/progress.json`（运行时生成）

```json
{
  "items": {
    "w0001": { "seen": 3, "correct": 2, "streak": 1, "lastSeen": "2026-11-28T21:10:00" }
  }
}
```

写入用「临时文件 + 原子替换」，防止断电写坏。

---

## 4. 出题算法

```
def make_question(direction, words, recent_ids):
    target = random_choice([w for w in words if w.id not in recent_ids])
    pool = [w for w in words
            if w.id != target.id
            and not (w.meaningKeys & target.meaningKeys)      # 同义词过滤
            and (direction == "zh2jp" ? w.written != target.written : True)]
    pool.sort(key=lambda w: w.pos != target.pos)             # 同词性优先，不打乱随机性
    same_pos = [w for w in pool if w.pos == target.pos]
    distractors = random.sample(same_pos, 3) if len(same_pos) >= 3 \
                  else random.sample(pool, 3)
    options = [target.meaning if direction == "jp2zh" else target.written] + \
              [d.meaning if direction == "jp2zh" else d.written for d in distractors]
    shuffle(options)
    assert len(set(options)) == 4        # 最后一道保险
    return Question(target, options, options.index(答案))
```

四道随机来源，缺一不可：

1. 抽哪个词 —— 随机，且最近 15 题内的词排除
2. 干扰项选谁 —— 随机（同词性池内）
3. 选项顺序 —— 随机打乱
4. 答案落在 A/B/C/D —— 由 3 自然保证，不需额外处理

---

## 5. 打包体积预算

| 组成 | 大小 |
|---|---|
| python311.dll + 运行时 | ~6 MB |
| tcl/tk 运行库 | ~12 MB |
| 标准库（裁剪后） | ~12 MB |
| 程序本体 + 词表 | ~2 MB |
| **onedir 合计** | **~35–45 MB** |
| 压缩包 | ~20 MB |

要点：
- **用 `--onedir`，不用 `--onefile`**。onefile 每次启动要解压到临时目录，冷启动 3–5 秒，还容易被杀软误拦。
- 不引入任何第三方包：无 numpy、无 PyQt、无 requests。tkinter 是标准库，零依赖。
- 不打包：离线词典库（~200MB+）、语音包（~100MB+）、Electron（~150MB 起）。
- 如果以后加朗读，走 Windows SAPI 系统语音，不打包音频资源，体积不变。

结论：1GB 上限是 4.5% 的用量，不构成约束。真正的体积风险来自「以后想加离线词典/语音」，那时再议。

---

## 6. 目录结构（MVP）

```
KotobaDojo/
├── DESIGN.md
├── main.py
├── app/
│   ├── ruby.py          # display 串解析 + Canvas 绘制
│   ├── loader.py        # JSON 读取 + 三条硬规则校验
│   ├── generator.py     # 出题 + 干扰项过滤
│   ├── progress.py      # 进度读写
│   └── ui/
│       ├── window.py    # 主窗口 + 页面切换
│       ├── page_quiz.py # 答题页（核心）
│       └── page_stats.py# 简单统计
├── data/
│   ├── words_n5.json
│   └── progress.json
├── tools/
│   └── validate_words.py  # 词表自检，写词时随时跑
└── build.ps1              # PyInstaller 打包脚本
```

没有 `questions_n5.json`，没有 `grammar_n5.json`。

---

## 7. MVP 里程碑

| 阶段 | 交付 | 验收 |
|---|---|---|
| M0 | `words_n5.json` 50 词 + `validate_words.py` | 校验全绿，ruby 拼接 = kana |
| M1 | `ruby.py` 渲染 + 答题页 | 学(がく)校(こう) 上下对齐，长词不溢出 |
| M2 | 出题 + 判分 + 进度 | 连点 100 题无重复不足 4 选项、无多答案 |
| M3 | 打包 | 换台没装 Python 的机器双击能跑，体积 < 50MB |

---

## 8. 验收测试

1. 生成 10000 题：选项恒 4 个、互不重复、有且仅有一个正确答案。
2. 答案位置 A/B/C/D 各占 22%–28%。
3. 连续 15 题不出现同一个词。
4. 灌入 `先生/教師`（同为老师）、`紙/髪`（同音）两组脏数据，必须被正确过滤或排除出题型。
5. 每个词的 `display` 拼接结果必须等于 `kana`，否则构建失败。

---

## 9. 現況（v0.3，已交付）

- 詞表：**860 詞**，來源為 `data/_parts/p1–p5.json`，由 `tools/build_words.py` 合併並校驗，
  產出 `data/words_n5.json`（**要改詞請改 parts 再跑腳本，或直接改產出檔**）。
- 介面語言：**繁體中文（台灣用語）**。
- 新增「錯題」模式：答錯自動進錯題本，在錯題模式答對才移出。
- 「中 → 日」排除一義多詞的條目（如 仕事／働く 都是「工作」），確保唯一答案。
- 打包：onedir **26.3 MB**，zip **10.8 MB**，輸出於 `release/`。

### 詞表編輯規則（新增詞時）

1. `display` 用 `漢字[讀音]`，括號只掛在漢字上，送假名寫在括號外。
2. 各段讀音拼起來必須等於 `kana`，否則 `tools/build_words.py` 會報錯。
3. 連濁／促音便的複合詞整詞一個讀音（`学校[がっこう]`）。
4. 近義詞給相同的 `meaningKeys`，這樣才不會互相當干擾項。

---

## 10. 間隔重複（v0.4）

Leitner 盒，答對推進、答錯退回起點，間隔固定遞增：

| box | 下次複習 |
|---|---|
| 0 | 10 分鐘後（剛答錯） |
| 1 | 1 天 |
| 2 | 3 天 |
| 3 | 7 天 |
| 4 | 21 天 |
| 5 | 60 天 |

- 記錄欄位：`progress.json → words[id] = {seen, correct, box, due, last}`，`due` 為本地時間 ISO 字串。
- 「複習 N」按鈕只抽**已到期**的詞（逾期最久的優先取 40 個）。
- 複習答對時提示「正確　3 天後再複習」，讓間隔可見。
- 舊進度檔沒有 `box` / `due` 時視為立刻到期，向後相容。
- 錯題本與 SRS 互不干擾：錯題是「當下不會」，SRS 是「什麼時候該再問一次」。

---

## 11. 首頁與每日節奏（v1.1）

- 啟動先到**首頁**：今日答題 / 連續天數 / 待複習 / 錯題 四張卡，主按鈕依到期數切換「開始複習（N）」或「開始練習」。
- 答題頁頂端有同樣的每日進度條，點「今日 N / 30」可切換目標（10 / 20 / 30 / 50）。
- 底部新增「首頁」「匯出」，順序：下一題 → 重置 → 匯出 → 首頁。
- 匯出兩種：
  - **Anki 用 CSV**：`日文[假名] / 假名 / 中文`，第一欄直接用 Anki 振假名語法。
  - **學習記錄 CSV**：含出現次數、正確率、box、下次複習；UTF-8 BOM，Excel 可直接開。

## 12. 三個已知風險的處理

| 風險 | 處理 |
|---|---|
| 兩實例互蓋進度 | `app/single.py` 用 Windows 具名 mutex 擋第二個實例，並把已開的視窗叫回前台 |
| onedir 不能只複製 exe | 發佈附 `使用說明.txt`，明講要保留 `_internal`；對外一律給 zip |
| 詞表有兩份 | `tools/build_words.py` 產完自動覆蓋 `release/KotobaDojo/data/words_n5.json`，不再需要手動同步 |

---

## 13. 多級別與例句（v1.2）

### 資料結構

```
data/
├── levels.json          # 級別清單（只顯示真的有 words.json 的）
└── n5/
    ├── words.json       # 860 詞
    ├── examples.json    # 例句，key 用書寫形（食べる / 大きい）
    └── progress.json    # 進度，每個級別獨立一份
```

加 N4 的步驟：`data/n4/words.json` 放好、`levels.json` 已經列了 n4，重開程式首頁就會出現 N4 按鈕。**不用改任何程式碼。**

### 例句

- `examples.json`：`{"食べる": ["朝ご飯にパンを食べます。", "早餐吃麵包。"]}`
- 載入時按 `written`（去括號的書寫形）合併，沒對到就留空，不會報錯。
- 目前覆蓋 **252/860**：動詞 163、い形容詞 64、な形容詞 25 全數完成；名詞 504 尚待補。
- 答完題會顯示在假名下方；單字簿也會帶上例句。

### 單字簿

「匯出 → 產生單字簿（HTML）」，用 `<ruby>` 標籤排版，瀏覽器打開即可列印成紙本。按詞性分章、依假名排序。

---

## 14. 單字簿分頁與例句全覆蓋（v1.3）

### 單字簿（App 內分頁）

- 首頁「單字簿」進入，獨立一頁，`Esc` 或「← 首頁」返回。
- 搜尋框即時篩選（150 ms debounce），可比對**漢字、假名、中文**三種欄位。
- 結果按假名排序，最多渲染 60 列（避免 860 列同時建 widget 卡頓），超過時提示再輸入關鍵字。
- 每列：假名 ruby + 中文 + 例句，滾輪可捲動。
- 頁面切換用 `self._page`（home / quiz / book）判狀態，不用 `winfo_ismapped`——
  `place` 覆蓋不會改變 mapped 狀態，會導致滾輪與 Esc 誤判。

### 例句

860/860 全覆蓋：名詞 504、動詞 163、い形容詞 64、な形容詞 25、副詞 37、數量詞 25、代名詞 17、接續詞 12、疑問詞 8、連體詞 5。

---

## 15. 單字簿改為視窗內繪製（v1.4）

- 不再為 860 筆各建 widget，改成在單一 Canvas 上只畫**可視範圍**的列（約 12 列）。
- 捲動時重畫；用 `(寬度, 筆數, 首列, 末列)` 當 key，範圍沒變就跳過 → 滾輪 70 ms → 15 ms。
- 每列兩行例句：日文（深灰）+ 中文（淺灰），解決只顯示日文的問題。
- 首次開啟 0.37 s（一次性字型載入），之後 0.01 s。

### 本輪修掉的 bug

| 現象 | 原因 | 修法 |
|---|---|---|
| 首頁／單字簿按 1–4、Enter 會偷偷作答背後的題目 | 事件處理沒看當前頁面 | `_page != "quiz"` 直接 return |
| 離開單字簿後搜尋 timer 仍在跑 | after 沒取消 | 切頁時 after_cancel |
| 單字簿 HTML 在 Python 3.11 會 SyntaxError | f-string 內嵌同名雙引號 | 先取變數再插值 |
| 版面未定時 scrollregion 寬度為 1 | 用 winfo_width 當下值 | 每次重繪更新 |
| 捲動時無條件重畫造成卡頓 | 缺範圍比對 | 加 `_drawn_key` |

---

## 16. 朗讀、回報、目標、打字、挖空、N4（v1.5）

| 功能 | 實作 |
|---|---|
| 例句朗讀 | `app/tts.py` 呼叫 Windows SAPI（透過系統內建腳本宿主）；開機背景偵測 Haruka/Ayumi/Ichiro/ja-JP，沒有語音就不顯示按鈕 |
| 問題回報 | 答題頁「有問題」寫入 `data/<級別>/reports.log`（時間、id、詞、模式） |
| 每日目標 | 答題數等於目標時，回饋文字追加「今日目標達成」（不覆蓋紅色錯誤提示） |
| 打字練習 | `app/typing.py` 正規化（去空白、片假名轉平假名、去句尾標點），假名或漢字都接受 |
| 例句挖空 | 把例句中的目標詞換成 `＿＿`，輸入答案同打字模式；挖不到就退回看中文打字 |
| N4 詞表 | `data/n4/` 首批 119 詞（含例句），與 N5 去重後寫入，id 為 `n4001…` |

### 這輪修的 bug

- 輸入框 Enter 會冒泡到全域鍵盤處理，等於「送出答案」後立刻跳下一題 → Entry 綁定回傳 `"break"`。
- 打字模式按 1–4 會被當成選擇題作答（`answer_index = -1`）→ `choose()` 在打字模式直接 return。
- 輸入列 `pack()` 排在頁尾 → 改成 `before=feedback`。
- 純假名詞在揭示區重複顯示（ruby canvas + meta）→ 沒有漢字讀音時不畫 ruby。
- 目標達成提示把紅色錯誤訊息改成綠色 → 只追加文字，不改顏色。

---

## 17. 手機版網頁與發佈（v1.6）

### 手機版

- `web/app.template.html` 是模板，`tools/build_web.py` 把詞表內嵌後輸出 `docs/index.html`（單檔 156 KB，979 詞）。
- 響應式：`viewport-fit=cover`、max-width 560、觸控目標 ≥ 52 px、支援深色模式、`380px` 以下縮小字級。
- 功能：N5/N4 切換、日→中／中→日四選一、單字簿即時搜尋、localStorage 記錄今日與正確率。
- 深連結：`#n4` 直接開 N4、`#book` 直接開單字簿。

### 本輪修的 bug

| 現象 | 原因 | 修法 |
|---|---|---|
| 切到 N4 首頁仍顯示「N5 860 詞」 | 標題文字在建構時寫死 | 改成 `self.home_sub` / `self.level_badge`，切級別時更新 |
| 視窗變窄時模式按鈕被切掉 | 標題與 5 顆按鈕同一列 | 模式按鈕移到第二列，可換行 |
| 深色模式下選中的 tab 白底白字 | `.tab.on` 用 `--ink` 當背景 | 改用 `--accent` |
| 背景執行緒直接呼叫 Tk（`after`） | 探測完成回呼在 worker thread | 改成主執行緒每 400 ms 輪詢 `tts.voice()` |
| 手機版 `#book` 進頁面被 header 擋住 | 瀏覽器自動捲到 anchor | 切換後 `scrollTo(0,0)` |

### 發佈

- GitHub：`https://github.com/alanchan20121201-prog/kotoba-dojo`
- 手機版（GitHub Pages）：`https://alanchan20121201-prog.github.io/kotoba-dojo/`
- Release（Windows zip）：`https://github.com/alanchan20121201-prog/kotoba-dojo/releases/tag/v1.5.0`
- v1.7.0（語音包與介面重構）：`https://github.com/alanchan20121201-prog/kotoba-dojo/releases/tag/v1.7.0`

---

## 18. 語音包與介面重構（v1.7）

### 新增

| 功能 | 實作 |
|---|---|
| 本機 MP3 朗讀 | `app/audio.py` 用 Windows MCI（`winmm`），每次獨立 alias，背景播放不阻塞 UI；完全不需要第三方套件 |
| 語音包產生 | `tools/build_audio.py`：VOICEVOX Engine（No.7 / アナウンス，speaker 30）→ EQ（350 Hz −2 dB、3500 Hz +3 dB、8000 Hz +2 dB）→ 兩段式 loudnorm −16 LUFS → 64 kbps / 24 kHz MP3；manifest hash 可中斷續跑 |
| 聽寫模式 | 從有單字音檔的詞抽題，播放單字後打字作答；「重聽」按鈕可再聽一次；漢字或假名都接受 |
| 答完自動朗讀 | `progress.json` 加 `auto_read` 開關；答對答錯都自動播一次例句音檔，首頁與頁尾都能切換 |
| 自訂詞表匯入 | `app/importer.py` 支援 JSON / CSV（有無表頭皆可）/ 純文字；寫入 `data/custom/` 並自動在 `levels.json` 註冊 |
| 單字簿篩選 | 詞性（全部／名詞／動詞／い／な／副詞／其他）與「只看錯題」；與即時搜尋可疊加 |
| 進度備份還原 | `app/backup.py`：把所有級別的 `progress.json` 裝進 zip；還原前先完整驗證，避免寫到一半失敗 |

### 刪除

- 即時系統朗讀：`app/tts.py` 與所有 SAPI 探測／播放呼叫
- `data/_parts/`、`tools/build_words.py`、`data/_audit.txt`、`data/n4/_src.json`
- 「匯出學習記錄 CSV」與「單字簿 HTML 匯出」

### 優化

- `ui.py` 從 1168 行拆成 `ui.py` + `ui_home.py` + `ui_quiz.py` + `ui_book.py`，共用的樣式常數移到 `theme.py`
- 進度寫檔改 debounce：答題先標 dirty，500 ms 後或切頁／關窗時才寫，不再每一題都重寫 JSON
- 單字簿改懶建立：首次開啟才建立 Canvas 與字型，縮短啟動時間
- 干擾項品質：排除共享例句的詞，同詞性優先，其次假名長度接近（差 ≤ 2）
- 單字簿搜尋：`_drawn_key` 加入列表 identity，避免 lucent 重繪；仍只畫可視範圍

### 本輪修的 bug

| 現象 | 原因 | 修法 |
|---|---|---|
| 語音檔生成到第 50 條被 safe-delete 擋住 | 每條都 `unlink(_tmp.wav)` | 共用同一個暫存檔反复覆寫，最後才刪 |
| w0089 / w0093 / w0094 編碼失敗 | VOICEVOX 對特定詞產生靜音，`measured_I=-inf` 超出 loudnorm 範圍 | 改為數值有效性檢查，無效時退回單段 loudnorm |
| 聽寫模式「重聽」按鈕跑到輸入框右邊 | `pack()` 順序在 entry 之後 | 改用 `before=self.answer_entry` |
| 匯入 CSV 沒有表頭時第一列被吃掉 | `DictReader` 永遠把首列當表頭 | 改用手動偵測，並依欄數／假名判斷欄位 |
| 缺少 `levels.json` 時匯入失敗 | `install()` 直接讀檔 | 補一個預設 manifest |
| 懶建立單字簿後 `show_home()` 找不到 `_search_job` | 屬性還沒建立 | `__init__` 先給初始值 `None` |
