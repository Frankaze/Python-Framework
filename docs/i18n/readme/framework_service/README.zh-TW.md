# Framework Service

[English](../../../../framework_service/README.md) · 繁體中文

供 Python 3.13 以上使用的共用 Service 生命週期、欄位指派追蹤、查詢映射與部分更新。

```python
from framework_service.models.dm_assigned_base import DmAssignedBase
from framework_service.models.dm_update_base import DmUpdateBase
from framework_service.services.application.service_base import ServiceBase
from framework_service.services.application.service_crawl_base import ServiceCrawlBase
```

```text
framework_service/
├── __init__.py
├── models/
│   ├── __init__.py
│   ├── dm_assigned_base.py
│   └── dm_update_base.py
└── services/
    ├── __init__.py
    └── application/
        ├── __init__.py
        ├── service_base.py
        └── service_crawl_base.py
```

Mapper 基底放在 `ServiceBase` 內，類別從定義模組匯入。`ServiceBase` 接受 Session factory 或既有 Framework UoW，擇一傳入。傳入 factory 時建立根 UoW，傳入 UoW 時沿用該物件，並由 UoW 處理 context 的進出。commit 需明確執行。多個 Service 要共用交易時，傳入子 UoW 組合。

## 指派型 Query 與 Update 模型

`DmAssignedBase` 用集合記錄明確設定的欄位，`assigned_fields` 回傳不可變快照。建構子直接初始化內部欄位，setter 設值後登記屬性名稱。預設 `None` 代表未指派，明確設定為 `None`、`False` 或零都算已指派。

Query 可繼承 `DmAssignedBase`，支援運算的 Update 繼承 `DmUpdateBase`，Read 與 Create 可獨立定義。`_assign_fields()` 依應用程式指定的參數與屬性對照呼叫 setter。省略的參數維持未指派，未知參數會在呼叫任何 setter 前拋出 `ValueValidationNotAllowedError`。

## 查詢與更新映射

`ServiceBase.MapperBase[TQuery]` 定義抽象類別方法 `to_conditions()`。`_get_query_conditions()` 在建立 Session 或執行 SQL 前拒絕缺少、未指派或映射結果為空的 Query。明確的 `None` 對應 `IS NULL`，省略欄位不產生條件。

`ServiceBase.UpdateMapperBase[TUpdate]` 定義 `to_update_values()`，由應用程式驗證並回傳 ORM 屬性與轉換後值的字典。可轉換 Enum、對應不同欄位名稱，並依可空性處理明確的 SQL NULL。`_get_update_values()` 拒絕缺少、未指派或結果為空的 Update。

`_apply_update(entity, update, mapper)` 驗證所有值，回傳是否安排變更。`DmUpdateBase` 透過 UoW 的 Session 委派給 `RepositoryBase.apply_update()`，舊的 `DmAssignedBase` Update 維持只指派。應用程式負責使用受追蹤的實體、檢查業務規則、在有更動時更新稽核欄位，以及決定 flush 和 commit。

## 更新運算

Setter 使用 `_parse_update_value(prop_field, obj_value)` 取得 operand。一般值採 `ASSIGN`，`(value, operation)` 可指定運算。各欄位聲明支援的運算，數字可加值、文字可附加，列舉、布林和日期只允許指派。Setter 直接定義值與 tuple 的型別。

```python
from framework_common.enums.enum_update_operation import EnumUpdateOperation

# An application-defined Update model with operation-aware setters.
_dm_update.instrument_name = "TSMC"
_dm_update.volume = (100, EnumUpdateOperation.INCREMENT)
_dm_update.instrument_name = ("(test)", EnumUpdateOperation.APPEND)
```

Getter 回傳 operand。`update_operations` 提供不可變快照。每個欄位最後一次指派生效，一般值會將運算重設為 Assign。格式錯誤、不支援的運算或 Increment／Append 的 `None` 在登記前拒絕。Mapper 繼續驗證型別、可空性、精度及欄位限制，資料庫驗證運算結果。

`to_update_operations()` 預設使用相同的模型與 ORM 名稱。名稱不同時與 `to_update_values()` 一起覆寫。Repository 接收轉換後的 operand 與運算對照，由外層 UoW flush 執行 SQL 加法與串接。NULL 依 SQL 傳播，加零與附加空字串跳過，其餘相對運算計為寫入。

此套件宣告不指定版本的 `sqlalchemy`，以可編輯路徑 `../framework_repository` 共用 SQLAlchemy 版本及 UoW。在本套件目錄用 `uv sync` 同步。

Mapper 基底方法以 `@abstractmethod` 和 `@classmethod` 辨識呼叫的子類別。沿用或明確呼叫基底實作時會拋出帶有 `owner_type=cls` 與 `method` 的 `FunctionValidationNotImplementedError`。具體的靜態方法覆寫仍支援，ABC 的實例化檢查仍有效。`_assign_fields()` 的未知參數錯誤會指出 `dic_values` 的 Parameter、排序後第一個未知名稱和排序後的允許名稱。

## 爬取互斥

爬取服務繼承 `ServiceCrawlBase`，一般 Service 繼承 `ServiceBase`。`_crawl_scope(scope)` 持有非阻塞 OS 檔案鎖。需要互斥的服務使用同一個應用程式範圍，從讀取來源、寫入、commit 到失敗回滾都持有鎖。爭用時拋出 `CrawlAlreadyRunningError`，HTTP 回應由 API 層決定，交易仍由呼叫者明確控制。

Windows 使用 `msvcrt.locking`，Unix 使用 `fcntl.flock`。工作程序需共用主機暫存資料夾及範圍。關閉或程序結束時釋放鎖，在仍有工作程序使用時應保留鎖檔。跨主機或隔離的容器需要分散式協調。可傳入 `fnc_running_error`，如 `PatchError.CrawlAlreadyRunningError`，僅爭用時才建立應用程式例外。
