# Framework Job

[English](../../../../framework_job/README.md) · 繁體中文

由 Frankaze 維護的可重用工作套件，需要 Python 3.13 以上。提供工作基底類別、支援手動執行的 Cron 排程器，以及由應用程式實作的契約（工作定義、API 認證、執行紀錄）。套件不依賴資料庫、ORM 或 Web 框架，HTTP 使用標準函式庫。

此套件集中維護 `APScheduler ==3.11.3`，並以可編輯的相對路徑依賴 `framework_common` 與 `framework_utility`。

## 結構

```text
framework_job/
├── job_scheduler.py                          JobScheduler
├── jobs/
│   ├── job_base.py                           JobBase
│   ├── job_api_base.py                       JobApiBase
│   └── job_service_base.py                   JobServiceBase
├── protocols/
│   ├── provider_api_auth_protocol.py         ProviderApiAuthProtocol
│   ├── provider_job_definition_protocol.py   ProviderJobDefinitionProtocol
│   └── recorder_job_execution_protocol.py    RecorderJobExecutionProtocol
└── viewmodels/
    ├── vmjb_definition.py                    VmjbDefinition
    └── vmjb_execution.py                     VmjbExecutionContext, VmjbExecutionResult
```

各層 `__init__.py` 保持空白，類別直接從定義模組匯入。

## 開發

在此套件目錄執行：

```powershell
uv sync --locked
```

此套件有獨立的虛擬環境與鎖定檔，不屬於 uv workspace，也不依賴使用它的應用程式套件。消費端以可編輯的相對路徑引用套件並繼承 APScheduler 版本。升級時先更新本套件的版本鎖定，再同步消費端的鎖定檔及環境。直接匯入 APScheduler 的消費端應宣告不指定版本的直接依賴。

## 使用方式

```python
from framework_job.job_scheduler import JobScheduler
from framework_job.jobs.job_api_base import JobApiBase
from framework_job.jobs.job_service_base import JobServiceBase


class JobSyncPrice(JobServiceBase[int]):
    """Sync prices; zero changed rows is still a success."""

    def _execute_service(self, vmjb_context: VmjbExecutionContext) -> int:
        with self._fnc_create_service() as _srv_price:
            return _srv_price.sync_price()

    def _evaluate_result(
        self, vmjb_context: VmjbExecutionContext, result: int, str_response: str | None
    ) -> VmjbExecutionResult:
        return VmjbExecutionResult(
            status=EnumJobExecutionStatus.SUCCEEDED,
            response=str_response,
            result_summary=f"{result} rows changed",
        )


scheduler: JobScheduler = JobScheduler(
    provider_job_definition, recorder_job_execution, provider_api_auth
)
scheduler.register("sync-price", JobSyncPrice(fnc_create_service))
scheduler.register("crawl-stock", JobApiBase(flt_timeout=60.0))

scheduler.run_now("sync-price")  # CLI: one manual run, no background threads

scheduler.start()  # Service: returns immediately
try:
    event_stop.wait()  # The entry point keeps the process alive.
finally:
    scheduler.shutdown()
```

範例省略了 ViewModel、列舉的匯入與工作的建構子。匯入套件或建立 `JobScheduler` 都不會啟動任何東西，只有 `start()` 會建立執行緒。

## 應用程式契約

| Protocol | 應用程式提供 |
| --- | --- |
| `ProviderJobDefinitionProtocol` | `list_enabled_jobs()` 在每次 `start()` 讀取；`get_job()` 在每次 `run_now()` 讀取 |
| `RecorderJobExecutionProtocol` | `start()` 提交一筆 Running 並回傳 ID；`finish()` 提交結果；`interrupt_stale()` 標記殘留的 Running。每次呼叫使用獨立交易，且可能來自多個執行緒 |
| `ProviderApiAuthProtocol` | `get_headers()` 在每次 API 執行時呼叫；沒有 API 需要認證時可省略 |

傳出的日期時間都帶 UTC 時區，寫入 `TIMESTAMP` 欄位前以 `function_datetime.to_utc_naive` 轉換。

`interrupt_stale()` 無法分辨殘留紀錄與另一個程序仍在執行的 `run_now()`，由實作決定哪些紀錄算殘留。同一組工作只執行一個排程器，套件沒有跨程序的鎖。

## 註冊規則

每個啟用的工作都必須註冊，不需自訂行為的 API 工作也一樣（可直接註冊 `JobApiBase`）。啟用的工作有下列情況時，`start()` 會在更動紀錄或排程之前拋出 `ValueError`：

- 尚未註冊，或 key 重複定義。
- 類型為 `API` 但不是 `JobApiBase`，或類型為 `SERVICE` 但不是 `JobServiceBase`。
- 類型為 `API` 但沒有完整的 http(s) `api_url`。
- Cron 或時區無效。

`cron_expression=None` 的工作不排程，只能手動執行。定義的變更在下次 `start()` 生效。

## Cron 規則

- 必須剛好 5 欄，以 IANA `time_zone` 解讀。
- 星期只接受 `*` 或英文名稱、範圍與清單，例如 `mon-fri`、`sat,sun`。數字會被拒絕，因為 APScheduler 3 的 0 是星期一，一般 Cron 的 0 是星期日。`*/2` 這類間隔與 `sun-mon` 這類跨週範圍也會被拒絕。
- 同時限制日期與星期時，APScheduler 要求兩者都符合，傳統 Cron 則是符合其一即可。

排程工作使用 `max_instances=1`、`coalesce=True`，錯過執行的寬限時間為 300 秒（`int_misfire_grace_seconds`）。`run_now()` 不受 `max_instances` 限制，可能與排程執行重疊，也可執行已停用的工作。

## 執行與紀錄

排程與手動執行共用同一流程：`recorder.start()`、執行工作、`recorder.finish()`。`schedule_at` 是排程的原定時間，手動執行時為 `None`。

- 例外會記為 `Failed`，response 留空，摘要包含例外類型與訊息；traceback 連同 `execution_id` 寫入 log。
- 摘要上限為 1000 字。
- 所有 response 與摘要在記錄前都會經過工作的 `mask_sensitive_text()`。預設保留原文，工作會接觸敏感資料時請覆寫。log 中的 traceback 不會遮罩。
- 工作必須回傳最終狀態；回傳 `Pending` 或 `Running` 會記為 `Failed`。
- `finish()` 本身失敗時記錄 CRITICAL 並拋出例外。

同一個工作實例會用於所有執行，不要把單次執行的狀態存在實例欄位。

### JobApiBase

預設送出沒有內容的 POST。任何狀態碼的回應本文都會保留，包括 4xx 與 5xx，上限 1 MiB。逾時或連線中斷會記為失敗，摘要註明遠端執行結果未確認（英文），2xx 本文短於 `Content-Length` 時也一樣。錯誤狀態碼的摘要維持 `HTTP <狀態碼>`，但不保留不完整的錯誤本文。不跟隨轉址，避免認證資訊送到其他主機；轉址視為失敗。

| 可覆寫項目 | 預設 |
| --- | --- |
| `http_method` | `POST` |
| `_build_query_params(vmjb_context)` | 無；回傳值會加在 `api_url` 原有的 query 之後 |
| `_build_body(vmjb_context)` | 無；回傳字典時以 JSON 送出 |
| `_evaluate_response(vmjb_context, int_status_code, str_response)` | 2xx 為成功。202 這類狀態不足以證明完成時請覆寫 |

### JobServiceBase

子類別實作 `_execute_service()` 與 `_evaluate_result()`。回傳值存成 JSON 文字：`None` 留空，`False` 與 `0` 會保留。支援日期時間、`Decimal`、`UUID` 與 `Enum`，其他物件請先轉成可保存的欄位。無法序列化的結果會寫入 log 並留空，不改變工作狀態。

## 測試

`framework_test/src/framework_test/unit/job/` 以離線方式測試本套件，使用 `framework_test/support/fakes/job/` 的記憶體 Fake。

[APScheduler 官方文件](https://apscheduler.readthedocs.io/en/3.x/)
