# Python Framework

[English](../../../README.md) · 繁體中文

版本：`v0.0.0`（尚未發布）· [版本歷程](../changelog/CHANGELOG.zh-TW.md) · [MIT License](../../../LICENSE)

由 Frankaze 維護，提供可重用的 Python 應用程式基礎元件。需要 Python 3.13 以上。

[文件索引](docs/README.zh-TW.md)

| 套件 | 共用功能 |
| --- | --- |
| [framework_common](framework_common/README.zh-TW.md) | 列舉工具、月份、時間週期、語系、中英韓 API 錯誤訊息與基礎例外 |
| [framework_repository](framework_repository/README.zh-TW.md) | 實體 mixin、Repository 基底、根／子 UnitOfWork 與讀取快取 |
| [framework_service](framework_service/README.zh-TW.md) | Service 生命週期、DmAssignedBase、DmUpdateBase、查詢驗證與支援運算的部分更新 |
| [framework_source](framework_source/README.zh-TW.md) | 來源逾時與請求間隔共用設定；Ollama 與 OpenAI 相容模型推論 Provider |
| [framework_fastapi](framework_fastapi/README.zh-TW.md) | ControllerBase、由應用程式組態的 ModelBase、存取層級與端點退役依賴，使用 Common 與 Repository |
| [framework_job](framework_job/README.zh-TW.md) | 以 APScheduler 3.x 實作的 JobScheduler（Cron 與手動執行）、API 與 Service 工作基底，以及工作定義、認證與執行紀錄的 Protocol，使用 Common 與 Utility |
| [framework_training](framework_training/README.zh-TW.md) | LoRA 微調套件，提供六種 TRL 資料集紀錄，只依賴 Common。訓練、評估與匯出待實作 |
| [framework_utility](framework_utility/README.zh-TW.md) | 可安裝的執行期工具，以可編輯路徑依賴 Common |
| [framework_tool](framework_tool/README.zh-TW.md) | 開發工具專案，集中管理 Ruff 版本、規則與檢查腳本 |
| [framework_test](framework_test/README.zh-TW.md) | 本機測試專案（不發行），以 pytest 分 unit、integration、stress 三層測試 Framework 套件 |

## 開發

各套件有自己的 `pyproject.toml`、`uv.lock` 與本機環境。請在目標套件目錄執行 uv 指令，這個儲存庫未採用 uv workspace。

```powershell
cd framework_service
uv sync
```

Service 透過可編輯的同層路徑引用 Repository。Windows 和 macOS 都應維持相對目錄結構，並在每台電腦各自執行 `uv sync`。Git 收錄原始碼、專案設定、`.python-version` 與鎖定檔，虛擬環境和快取由各機器自行建立。

根目錄 `ruff.toml` 繼承 `framework_tool` 的規則，並宣告 Framework 各套件是第一方套件。使用該專案鎖定的 Ruff 版本檢查程式碼。

```powershell
.\framework_tool\scripts\scpt_check_python.ps1
```

## 應用程式分工

Framework 套件維持獨立，業務實體、模型、解析器、列舉、設定、環境檔與資料庫驅動配置由各應用程式負責。各應用程式保有自己的 Base 類別以加入專案行為。

| 套件 | 類別位置 |
| --- | --- |
| Repository | `models/` 放通用與標準實體基底，`repositories/` 放對應的 Repository 基底 |
| Service | `models/dm_assigned_base.py` 與 `services/application/` 內的 `service_base.py`、`service_crawl_base.py` |
| Source | 套件根目錄的 `source_base.py`，供各來源群組共用 |
| FastAPI | `controllers/controller_base.py`、`controllers/dependencies/`、`models/model_base.py` |

`UnitOfWork` 和 `DatabaseSessionManager` 位於 `framework_repository` 套件根目錄。應用程式結合 Framework 的實體 mixin 與 SQLAlchemy 的 `DeclarativeBase`，自行管理 registry 與 metadata。API 模型共用由應用程式管理的 Session manager，讓每個程序共用一個連線池。關閉時等操作完成後呼叫一次 `close()`。

FastAPI 套件直接依賴 FastAPI 與 Common，沿用 Repository 鎖定的 SQLAlchemy 版本，並提供可重用的請求依賴。共用列舉放 Common，HTTP 驗證與回應組裝放 FastAPI。Framework 目前透過 uv 路徑相依支援本機開發，遠端發布與部署尚未設定。

## 共用依賴版本

| 依賴 | 版本維護位置 | 目前版本 |
| --- | --- | --- |
| SQLAlchemy | framework_repository/pyproject.toml | `sqlalchemy==2.1.8` |
| FastAPI | framework_fastapi/pyproject.toml | `fastapi==0.162.2` |
| Pydantic | framework_fastapi/pyproject.toml | `pydantic==2.14.3` |
| APScheduler | framework_job/pyproject.toml | `apscheduler==3.11.3` |

使用 SQLAlchemy 的套件保留不指定版本的直接依賴，透過直接或間接依賴 Repository 取得相同版本。FastAPI 套件的獨立環境也依此解析。每個虛擬環境安裝自己的副本，更新版本後須在各受影響套件執行 `uv lock` 和 `uv sync --locked`。獨立的鎖定檔需要個別更新。

消費端直接從第三方的公開模組匯入類別。使用 FastAPI 和 Pydantic 的 API 保留不指定版本的直接依賴，並各自選擇 FastAPI extras。使用 Job 的應用程式會沿用它的 APScheduler 版本。Common 與 Source 無須因此引入 Web 或排程依賴。

ILeague 與 IndicatorBlitz 本機開發皆使用可編輯的 Framework 來源。更新 Framework 的版本鎖定並重新整理消費端後，產品會沿用同一版本。只提高 Framework 套件版號不會更新消費端鎖定檔或重新載入執行中的應用程式。

更新相關版本後，可從本儲存庫根目錄執行下列 PowerShell，重新整理 Framework 和兩個產品。既有鎖定版本會保留，除非新限制要求調整。

```powershell
$lst_str_projects = @(
    "framework_repository",
    "framework_service",
    "framework_fastapi",
    "framework_job",
    "../indicator-blitz/src/indicatorblitz_repository",
    "../indicator-blitz/src/indicatorblitz_service",
    "../indicator-blitz/src/indicatorblitz_api",
    "../indicator-blitz/src/indicatorblitz_job",
    "../ileague/src/ileague_repository",
    "../ileague/src/ileague_service",
    "../ileague/src/ileague_api"
)
foreach ($str_project in $lst_str_projects) {
    uv lock --project $str_project
    if ($LASTEXITCODE -ne 0) { throw "Lock failed: $str_project" }
    uv sync --locked --project $str_project
    if ($LASTEXITCODE -ne 0) { throw "Sync failed: $str_project" }
}
```

審查後，在各儲存庫一起提交依賴宣告與鎖定檔。CI 執行 `uv sync --locked`，鎖定檔須預先更新。

## 直接從定義模組匯入

套件根目錄的 `__init__.py` 為空，子套件初始化檔也不重新匯出類別。請直接從定義模組匯入，例如 `from framework_service.services.application.service_base import ServiceBase` 或 `from framework_repository.unit_of_work import UnitOfWork`。移動類別時須同步調整引用。

## 授權

本方案採用 [MIT License](../../../LICENSE) 授權。
