# kor2bopo

韓文 → 繁中空耳、注音與拼音。適用於一般文字、對話與歌詞。

Convert Korean text into Traditional Chinese pronunciation cues using Chinese characters, Zhuyin (Bopomofo), or romanization.

**[開啟網頁版 ／ Web app](https://kor2bopo.vercel.app/)**

可貼上文字或載入 UTF-8 `.txt`，支援逐句、逐詞、收音顯示與原文／空耳對照。可複製結果或下載 `.txt`。

## 輸出範例

兩種格式都優先使用國字。沒有合適的國字時，通常用所選的注音或羅馬拼音補上。

| 韓文 | 國字＋注音 | 國字＋羅馬拼音 |
| --- | --- | --- |
| 안녕하세요. | 安牛ng哈ㄙㄝ唷. | 安牛ng哈say唷. |

程式先依逐句或逐詞模式判斷韓文讀音，再用相近的中文讀音選字，最後套用固定詞組和所選的顯示格式。逐句會考慮詞與詞之間的音變，逐詞會分開處理每個詞。詳見[轉換規則](docs/CONVERSION-RULES.md)。

## 命令列

安裝 Python 3.12 與相依套件後，可用命令列轉換：

```sh
python -m pip install -r requirements.txt
python kor2zuy.py --help
```

命令列也支援 JSON 輸出（`--json`）與[自訂固定詞組](docs/CONVERSION-RULES.md#自訂固定詞組)。

參見 [第三方授權](THIRD-PARTY-NOTICES.md)與[專案授權](LICENSE)。

本版本的 HanjaHanja 資料僅保留 `word`、`hanja`、`source`，保留原授權和署名。
