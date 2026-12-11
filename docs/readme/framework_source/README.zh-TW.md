# Framework Source

[English](../../../framework_source/README.md) · 繁體中文

提供外部資料來源的共用設定，需要 Python 3.13 以上，執行期不需要第三方套件。

```python
from framework_source.source_base import SourceBase
```

`SourceBase` 位於 `framework_source/source_base.py`。應用程式可沿用此結構，將來源基底放在套件根目錄，旁邊依需要建立 `data/`、`intelligence/` 等來源群組。

`SourceBase` 提供唯讀的 `timeout` 和 `request_interval`，預設分別為 30.0 和 1.0 秒。它只儲存設定，由具體的來源用戶端負責開啟連線、發送請求與套用間隔。

應用程式可繼承 `SourceBase` 加入全站共用行為。網站專用的用戶端、解析器及來源模型由各應用程式維護。
