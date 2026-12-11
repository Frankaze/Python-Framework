# Framework Job

[English](../../../framework_job/README.md) · 繁體中文

由 Frankaze 維護的可重用工作套件，需要 Python 3.13 以上。此套件骨架集中維護 `APScheduler ==3.11.3`，解析結果收錄於 `uv.lock`，並和其他套件一樣提供空的 `__init__.py` 與 `py.typed`。

## 開發

在此套件目錄執行：

```powershell
uv sync --locked
```

此套件有獨立的虛擬環境與鎖定檔，不屬於 uv workspace，也不依賴使用它的應用程式套件。消費端以可編輯的相對路徑引用套件並繼承 APScheduler 版本。升級時先更新本套件的版本鎖定，再同步消費端的鎖定檔及環境。直接匯入 APScheduler 的消費端應宣告不指定版本的直接依賴。

## 目前範圍

工作類別、排程器組態、註冊、生命週期、執行紀錄和錯誤處理待設計。匯入套件不會啟動排程器或執行工作。範例工作、Base 類別與可執行入口尚未加入。

[APScheduler 官方文件](https://apscheduler.readthedocs.io/en/3.x/)
