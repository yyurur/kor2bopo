# kor2bopo

線上韓文空耳工具，貼上韓文即可轉成中文空耳，可選擇注音或拼音對照原文發音。

Convert Korean text into Traditional Chinese pronunciation cues using Chinese characters, Zhuyin (Bopomofo), or romanization.

한국어 발음을 번체 한자, 주음부호 또는 로마자로 표기하는 도구입니다.

**[開啟 kor2bopo 網頁](https://kor2bopo.vercel.app/)**

可貼上文字或載入 UTF-8 `.txt`，支援逐句、逐詞、收音顯示與原文／空耳對照。可複製結果或下載 `.txt`。

## 輸出範例

兩種格式都優先使用國字。沒有合適的國字時，通常用所選的注音或羅馬拼音補上。

| 韓文 | 國字＋注音 | 國字＋羅馬拼音 |
| --- | --- | --- |
| 안녕하세요. | 安妞ng哈ㄙㄟ唷. | 安妞ng哈say唷. |

程式先依逐句或逐詞模式判斷韓文讀音，再用相近的中文讀音選字，最後套用固定詞組和所選的顯示格式。逐句會考慮詞與詞之間的音變，逐詞會分開處理每個詞。詳見[轉換規則](docs/CONVERSION-RULES.md)。

## 用 AI 批次轉換

如果你有多段韓文或多份文件，可以請 Codex、Claude Code 等能讀取檔案並執行程式的 AI 工具，使用 kor2bopo 批次處理。把下面的指令貼給 AI，再提供要轉換的內容。

```text
請使用 kor2bopo（https://github.com/yyurur/kor2bopo），
把我貼上的文字、附上的檔案，或指定資料夾內的韓文轉成繁體中文空耳。

請保留原文與段落順序，並將原文和空耳對照呈現。
請使用逐句模式，以國字＋注音輸出。
如果有多份檔案，請將每份結果分開儲存，保留原檔。
如果有無法讀取的內容，請列出來。
```

可以把「國字＋注音」換成「國字＋羅馬拼音」，也可以指定直接顯示結果或另存成檔案。

## 命令列

安裝 Python 3.12 與相依套件後，可用命令列轉換：

```sh
python -m pip install -r requirements.txt
python kor2zuy.py --help
```

命令列也支援 JSON 輸出（`--json`）與[自訂固定詞組](docs/CONVERSION-RULES.md#自訂固定詞組)。

參見 [第三方授權](THIRD-PARTY-NOTICES.md)與[專案授權](LICENSE)。

本版本的 HanjaHanja 資料僅保留 `word`、`hanja`、`source`，保留原授權和署名。
