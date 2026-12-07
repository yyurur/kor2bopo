# Third-party notices

kor2bopo 自行開發的程式、原創轉換規則及可公開文件與測試採 [MIT License](LICENSE)（Copyright (c) 2026 yyurur）。第三方資料、相依套件及其他第三方內容不適用本專案 MIT 授權，仍依各自授權及權利條件使用。

## Bundled dictionary data

| 資料 | 授權 | 來源 |
|---|---|---|
| McBopomofo 小麥注音 | MIT | [openvanilla/McBopomofo](https://github.com/openvanilla/McBopomofo/tree/b9487570054bda879448a53b2cb05cd0c68186ee) |
| HanjaHanja 한자한자 | [CC BY-SA 2.0 KR](https://creativecommons.org/licenses/by-sa/2.0/kr/) | [ongocompany/hanjahanja-dict](https://github.com/ongocompany/hanjahanja-dict/tree/bedd7ebe1ac2fe2cb4e20aa5d107c986875d6390) |

- McBopomofo：Copyright (c) 2011-2026 Mengjuei Hsieh et al.。保留 [原授權](data/McBopomofo-LICENSE.txt)及[來源版本](data/McBopomofo-version.txt)。
- HanjaHanja：原詞條來源 국립국어원 우리말샘 · 표준국어대사전；漢字標記 한자한자 (HanjaHanja)。保留 [原授權與署名](data/HanjaHanja-LICENSE.txt)及[來源版本](data/HanjaHanja-version.txt)。本版僅保留 `word`、`hanja`、`source` 欄位，移除 `reading`、`meaning`、`level`，共保留 31,468 筆資料。此資料仍依 CC BY-SA 2.0 KR 授權散布。

## Dependencies

| 套件 | 授權 |
|---|---|
| [g2pK 0.9.4](https://pypi.org/project/g2pK/0.9.4/) | Apache-2.0 |
| [python-mecab-ko 1.3.7](https://pypi.org/project/python-mecab-ko/1.3.7/) | BSD-3-Clause |
| [koroman 1.0.16](https://pypi.org/project/koroman/1.0.16/) | MIT |

使用者透過 pip 自行安裝相依套件；本專案不隨附第三方 wheel、原生函式庫、完整環境或 EXE。間接依賴包括 Apache-2.0 的 jamo、NLTK、MeCab 詞典，以及 GPL-3.0-or-later 的 KoNLPy 等，均適用其原授權。g2pK 宣告 KoNLPy 為依賴；目前經 Windows/Ubuntu 兩種轉換模式驗證，實際使用 python-mecab-ko，測試中未載入 KoNLPy。未來若改變依賴或散布方式，應重新確認授權。

CMUdict 0.6 由 NLTK 下載，未隨專案散布；來源 Carnegie Mellon University（[資料授權](https://github.com/nltk/nltk_data/blob/gh-pages/packages/corpora/cmudict.xml)）。

## References

- [韓國國立國語院標準發音法](https://www.korean.go.kr/kornorms/regltn/regltnView.do?regltn_code=0002)、[韓國語基礎辭典](https://krdict.korean.go.kr/)及官方問答：發音規則與個別讀音核對。
- [田多惠（2018）《台灣韓中空耳之音韻分析》公開摘要](https://ah.lib.nccu.edu.tw/item?item_id=133428)、[MOOMOO Chants](https://moomoo.fans/pronunciation)及其他公開韓文教學／空耳用例：近音映射參考。

不包含第三方完整歌詞、音檔、空耳作品或論文全文。所有第三方權利及原授權均予保留。
