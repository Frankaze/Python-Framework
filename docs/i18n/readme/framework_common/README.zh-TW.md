# Framework Common

[English](../../../../framework_common/README.md) · 繁體中文

供 Python 3.13 以上應用程式使用的共用基礎，執行期無第三方依賴。

## 函式與列舉

- `function_enum.py` 按名稱查找列舉成員，忽略大小寫。查無時回傳 `None`，輸入空白會保留，且只按名稱比對。
- `function_string.validate()` 依規則檢查文字型別、可空性、空字串、長度、ASCII 與前後空白。`function_integer.validate()` 檢查精確整數型別（排除 bool）、可空性與包含端點的範圍。
- `function_datetime.to_utc_aware()` 為已知是 UTC 的 naive datetime 加上 UTC 時區，讓 JSON 帶有 offset。`None` 和已有時區的值照原樣回傳。`to_utc_naive()` 將 aware 值轉為 UTC 再移除 offset，用於儲存。`None` 原樣回傳，naive 值則拋出 `ValueError`。
- `EnumMonth` 使用 1 到 12。`EnumEchartsPane` 的 `MAIN`（`Main`）表示疊在價格區，`SUB`（`Sub`）放在下方獨立區。
- `enums/content/` 放貼文、公告、FAQ 等共用列舉。
  - `EnumContentPublishStatus` 有 `DRAFT`、`PUBLISHED`、`ARCHIVED`、`EXPIRED`。封存是發表後手動撤下，過期則由排程在超過結束時間時撤下。
  - `EnumContentSort` 有 `FEED`（置頂優先，其次最新發布）、`LATEST_PUBLISHED`、`OLDEST_PUBLISHED`、`RECENTLY_UPDATED`、`RECENTLY_CREATED` 與 `SEQUENCE`（手動序號升冪）。各排序最後以主鍵決定順序，服務宣告所支援的項目。
  - `EnumContentVisibility` 從最窄到最廣為 `PRIVATE`、`FRIENDS_ONLY`、`VIP_ONLY`、`MEMBERS_ONLY`、`PUBLIC`。擁有者一律可看與管理。好友關係和方案資格須由應用程式實作後才能使用對應層級。IndicatorBlitz 使用於 `tb_user.visibility` 和 `tb_user_strategy.visibility`，ILeague 使用於 `tb_user.visibility`。
  - `EnumPostCategory` 區分 `ANNOUNCEMENT`、`DEV_LOG`、`RELEASE`。新增分類會影響所有消費端。
- `EnumLanguage` 有 `EN_US`（`en-US`）、`ZH_TW`（`zh-TW`）、`KO_KR`。
- `EnumTimeframe` 使用 Second、Minute、Hour、Day、Week、Month、Quarter、Year 等完整字串。
- `EnumCurrency` 以 ISO 4217 代碼表示法幣、以市場符號表示加密資產。成員定義為 `(code, EnumCurrencyType)`，`.value` 保留代碼，唯讀 `currency_type` 回傳分類。分類包含 `FIAT`、`CRYPTO`、`STABLE`、`TOKEN`。
- `EnumMarketIdentifierCode` 使用 ISO 10383 MIC `XTAI` 和 `ROCO`。新增市場會影響所有消費端。
- `EnumUpdateOperation` 的 `ASSIGN`、`INCREMENT`、`APPEND` 表示取代、加值與附加。運算及 NULL 行為由 Service 的 `DmUpdateBase` 和 Repository 的 `apply_update()` 處理。
- `EnumAccessLevel` 依序為 `GUEST`、`STANDARD`、`ADMIN`，高層級包含低層級。`is_at_least(enm_access_level)` 按宣告順序比較。使用者表只儲存 `Standard`、`Admin`，服務拒絕寫入 `Guest`。Role 一詞保留給日後的角色與權限設計。
- `EnumUserType` 的 `PERSONAL` 需電子郵件與密碼，初始待驗證。`SYSTEM` 供腳本與工作使用，只有 API key，狀態為 Active 或 Locked。`SHARED` 多人共用登入，需要密碼，初始啟用。類型不限制可用的存取層級。
- `EnumUserStatus` 有 `PENDING_VERIFICATION`、`ACTIVE`、`LOCKED`、`CLOSED`。只有 Active 可登入或使用 API key。鎖定或關閉撤銷工作階段，關閉代表依擁有者要求停用。電子郵件驗證和密碼重設各有流程。
- `EnumUserLockReason` 有 `TOO_MANY_FAILED_SIGN_INS`（期滿自動解除）、`SUSPICIOUS`（管理員查核後解除）、`POLICY_VIOLATION`（有期限或永久）、`ADMINISTRATIVE_HOLD`（行政原因）。
- `EnumUserTokenPurpose` 有 `SESSION`、`EMAIL_VERIFICATION`、`PASSWORD_RESET`。各種 token 均存雜湊且具有效期。只有 Session 可驗證 API 請求。一次性代碼只供原流程使用，使用或替換後撤銷。服務帳號 API key 另行儲存。
- `EnumJobExecutionType` 用 `API` 或 `SERVICE` 表示透過 API 或直接呼叫 service。
- `EnumTrainingDataType` 依 TRL 紀錄形狀分類，共六種。值採 PascalCase。

## 結構化例外

`ErrorBase` 是應用程式例外的基底。`ErrorContainerBase` 提供可繼承的巢狀 `TypeValidationError`、`ValueValidationError`，實作位於 `errors/standalones/validation/`。容器本身提供分類，個別例外可透過共同型別攔截。業務列舉及自訂錯誤由應用程式管理，直接從定義模組匯入。

`PersistenceError` 集中 `AlreadyActiveError`、`ClosedError`、`TransactionMarkedForRollbackError` 和 `TransactionRollbackRequestedError`。已關閉和 rollback-only 錯誤以唯讀 `method` 帶出嘗試執行的函式。`CrawlAlreadyRunningError(str_target)` 帶有唯讀 `target` 表示爬取互斥衝突。`CrawlSubUnitOfWorkNotAllowedError` 適用於必須自行提交的爬取，由應用程式的爬取容器公開。

`ModelInferenceError`（`errors/containers/model_inference_error.py`）集中一次 AI 模型 Provider 呼叫的失敗。`ProviderError` 在有回應時以唯讀 `response_content` 保留原始回應文字；`RequestTimeoutError`、`ProviderUnavailableError`、`HttpStatusError`（另有 `status_code`）與 `ResponseInvalidError`（另有 `reason`）繼承它。`OutputInvalidError`（帶 `reason`）表示模型輸出不符 prompt 的 schema，直接繼承 `ErrorBase`。由 `framework_source.intelligence` 的 Provider 拋出。

`MapperValidationError` 帶有唯讀 `mapper_type` 和實際函式 `method`，`MapperValidationResultEmptyError` 表示已指派輸入映射為空。`FunctionValidationError` 帶有唯讀 `owner_type` 與 `method`，子類別 `FunctionValidationNotImplementedError` 表示方法未實作。

```python
from framework_common.enums.enum_currency import EnumCurrency
from framework_common.enums.enum_echarts_pane import EnumEchartsPane
from framework_common.enums.enum_market_identifier_code import EnumMarketIdentifierCode
from framework_common.enums.enum_month import EnumMonth
from framework_common.enums.enum_timeframe import EnumTimeframe
from framework_common.enums.enum_update_operation import EnumUpdateOperation
from framework_common.enums.enum_access_level import EnumAccessLevel
from framework_common.errors.error_base import ErrorBase
from framework_common.errors.standalones.crawl.crawl_already_running_error import (
    CrawlAlreadyRunningError,
)
from framework_common.errors.standalones.validation.type_validation_error import (
    TypeValidationError,
)
from framework_common.errors.standalones.validation.value_validation_error import (
    ValueValidationError,
)
from framework_common.functions import function_enum
```

`TypeValidationError` 提供唯讀 `field`、`expected_type`、`actual_type`、`is_none_allowed`。其 `obj_field` 接受原始 property 或 `inspect.Parameter`。型別屬性持有類別物件。建構子須提供所有參數，拒絕 `None` 時以 `type(None)` 表示實際型別。驗證由呼叫端執行，可用 `error.field.fget.__name__` 或 `error.field.name` 取得名稱。Query／Update 使用 `dm_query`／`dm_update` 的 Parameter，預期型別為 `DmAssignedBase`。

```python
raise TypeValidationError(
    obj_field=ExampleModel.name,
    typ_expected_type=str,
    typ_actual_type=int,
    bol_is_none_allowed=False,
)
```

`ValueValidationError` 提供唯讀 `field`、`expected_value`、`actual_value`。三個建構參數皆必填，`None`、`False` 和 `0` 保留為實際值。`obj_field` 接受 property、`inspect.Parameter` 或其 tuple。`MustDiffer` 的另一欄位接受相同形式。`ExactlyOneRequired` 使用依序排列的 `tpl_fields` 和對應的 `tpl_actual` 存在旗標。

子類別包括 Required、Length、Range、Format、CharacterSet、NotAllowed、ExactlyOneRequired、MustDiffer，各自保存界限、長度單位、格式、允許值或另一欄位等規則。Query／Update 輸入為 `None` 時用 `ValueValidationRequiredError`，沒有指派欄位時用最小長度 1、最大長度不限的 `ValueValidationLengthError`。Repository 範圍檢查用 `ValueValidationRangeError` 搭配 Parameter。

Service 建立時要求 Session factory 或 UoW 二擇一。都提供或都缺少時，`ValueValidationExactlyOneRequiredError` 以 `(fnc_session_factory, uow)` 的 Parameters、兩個存在旗標與期望數量 1 說明。`ValueValidationNotAllowedError` 用於未知名稱或不在允許清單的值。解譯器或函式庫產生的例外仍依原行為傳遞。

```python
raise ValueValidationError(
    obj_field=ExampleModel.status,
    obj_expected="enabled",
    obj_actual="disabled",
)
```

## API 錯誤碼

```python
from framework_common.enums.enum_api_error_code import EnumApiErrorCode
from framework_common.enums.enum_language import EnumLanguage

_enm_error: EnumApiErrorCode = EnumApiErrorCode.API_RETIRED
_str_code: str = _enm_error.value
_str_message_en: str = _enm_error.message_en
_str_message_zh_tw: str = _enm_error.message_zh_tw
_str_message_ko_kr: str = _enm_error.message_ko_kr
_str_message: str = _enm_error.get_message(EnumLanguage.KO_KR)
```

| 代碼 | 繁中訊息 |
| --- | --- |
| `API_RETIRED` | 此 API 端點已停止服務。 |
| `TOKEN_INVALID` | 驗證權杖無效。 |
| `SIGN_IN_REQUIRED` | 請先登入才能使用此 API 端點。 |
| `ACCESS_LEVEL_INSUFFICIENT` | 您的存取等級無法使用此 API 端點。 |
| `SIGN_IN_FAILED` | 帳號或密碼錯誤。 |
| `ACCOUNT_LOCKED` | 此帳號已鎖定。 |
| `ACCOUNT_UNAVAILABLE` | 此帳號尚未啟用或已關閉，無法登入。 |

`EnumApiErrorCode` 使用標準函式庫 Enum，`.value` 提供大寫的公開字串，訊息屬性為唯讀。`get_message(enm_language=EnumLanguage.EN_US)` 依共用語系選擇英、繁中或韓文。HTTP 狀態、路由與驗證由應用程式控制。

## 驗證參數命名

驗證 helper 接受 `obj_actual`，確認型別後使用具體的 `str` 或 `int` 區域變數。異質資訊使用 `obj_expected`、`obj_expected_format`、`obj_other` 等名稱。Tuple 參數使用 `tpl_allowed_values`，或使用二擇一的 `tpl_fields`、`tpl_actual`。整數與字串驗證函式以 `prop_field` 接收 `property`。範圍界限用 `num_minimum`、`num_maximum`，型別為 `int | float | None`。公開屬性仍使用 `field`、`actual_value`、`minimum`、`maximum` 等原名，呼叫端若用 keyword argument 應採上述參數名。
