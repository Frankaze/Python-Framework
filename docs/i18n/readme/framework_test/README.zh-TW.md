# Framework Test

[English](../../../../framework_test/README.md) · 繁體中文

由 Frankaze 維護的 Python Framework 共用測試底座與本機測試專案，需要 Python 3.13 以上。

這是使用 `uv_build` 的可安裝套件（`src/framework_test/`）：在 `[project] dependencies` 集中鎖定共用 `pytest` 版本，讓產品測試專案（如 `ileague_test`）可透過可編輯路徑引用 `framework-test`，沿用同一版 `pytest` 並共用未來的測試輔助工具或 Fake。受測的 Framework 套件（如 `framework-common`）宣告在 `test` 依賴群組，僅於測試需要時加入。

## 開發

在此專案目錄執行：

```powershell
uv sync --locked --group test
uv run --locked --group test pytest
```

`uv.lock` 由 `uv lock` 產生，請勿手動修改。

## 測試層級

測試目錄位於 `src/framework_test/` 內。套件根目錄 `__init__.py` 保持空白，各層資料夾內不放 `__init__.py`，並以 `--import-mode=importlib` 與 `--strict-markers` 執行 pytest。

| 資料夾 | Marker | 預設收集 |
| --- | --- | --- |
| `src/framework_test/unit/` | `unit` | 是 |
| `src/framework_test/integration/` | `integration` | 是 |
| `src/framework_test/stress/` | `stress` | 否，需明確指定路徑 |

另已註冊跨層的 `smoke` marker，可與上述層級 marker 疊加使用（例如同時標註 `@pytest.mark.integration` 與 `@pytest.mark.smoke`）。

`testpaths` 只列 `src/framework_test/unit` 與 `src/framework_test/integration`，因此不帶路徑執行 `pytest` 時只收集這兩層。可用 marker 選擇層級，壓力測試則指定路徑執行：

```powershell
uv run --locked --group test pytest -m unit
uv run --locked --group test pytest src/framework_test/stress
```

不要把 `.` 當成路徑傳入，否則會略過 `testpaths`。`src/framework_test/integration/` 與 `src/framework_test/stress/` 目前只保留 `.gitkeep`。

`src/framework_test/conftest.py` 保留給各層共用的 fixture 與 hook，目前尚未定義。

## 測試支援

`src/framework_test/support/` 放各產品測試專案共用的測試程式。它不在 `testpaths` 內，模組也不以 `test_` 開頭，pytest 不會收集。產品專案從 `framework_test` 匯入；只和單一產品有關的支援程式留在該產品的測試專案。

| 模組 | 內容 |
| --- | --- |
| `support/fakes/repository/fake_unit_of_work.py` | `FakeUow` 計算 commit 與 rollback 次數；`FakeSession` 從 101 開始配發 ID 並記錄加入的實體；`EntityWithIdProtocol` 是「有可寫入整數 `id` 的實體」的 `Protocol` |
| `support/fakes/source/fake_url_opener.py` | `FakeOpener` 取代 urllib opener，回傳內容或拋出錯誤，並記錄每次的請求與逾時秒數；`FakeResponse` 是它回傳的位元組內容，帶有狀態碼與內容類型 |
| `support/fakes/job/` | `FakeProviderJobDefinition`、`FakeProviderApiAuth`、`FakeRecorderJobExecution` 與 `FakeJobService` 在記憶體中保存工作定義、認證、紀錄與結果。它們會匯入 `framework_job`，使用端需安裝該套件 |

其他通用 fake 以 `Protocol` 描述需要的能力，不匯入 `framework_repository` 等套件，讓 `framework_test` 的執行期依賴維持只有 `pytest`。

## 目前範圍

`src/framework_test/unit/common/functions/test_function_datetime.py` 以 9 個案例測試 `framework_common.functions.function_datetime` 的 `to_utc_aware` 與 `to_utc_naive`：

| 函式 | 案例 |
| --- | --- |
| `to_utc_aware` | `None` 輸入；naive UTC 值加上 `UTC`；UTC aware 值維持不變；`+08:00` 值跨日轉成前一天的 UTC；`-05:00` 值跨日跨年轉成後一天的 UTC |
| `to_utc_naive` | `None` 輸入；UTC aware 值去除時區；`+08:00` 值先跨日轉成 UTC 再去除時區；naive 值引發 `ValueError` |

`src/framework_test/unit/utility/` 測試 `framework_utility` 的三個模組（參數化展開後共 54 個案例），為此在 `test` 依賴群組加入 `framework-utility`。

| 檔案 | 案例 |
| --- | --- |
| `auth/test_sign_in_policy.py` | 使用者名稱經 NFKC、去除前後空白並轉小寫；密碼經 NFKC 並保留空白；新密碼在 NFKC 前後都須為 8 到 128 字元；只有 Locked 算鎖定、只有 Active 可登入；失敗會累計，Active 達上限上鎖，已鎖定不再累計，PendingVerification 與 Closed 不會上鎖；失敗登入鎖在 `lock_until_at` 當下解除並重設所有欄位，未到期、無期限與管理員設定的鎖維持；登入成功歸零；session 依設定小時數到期並捨去微秒 |
| `token/test_token_generator.py` | 預設 token 為 43 個 URL-safe 字元；前綴在最前面；位元組數決定長度；每次都不同；`hash` 符合 SHA-256 測試向量、結果固定、以 UTF-8 計算 |
| `password/test_password_hasher.py` | hash 為加鹽的 Argon2id 且不含密碼；`verify` 接受正確密碼、拒絕其他密碼，非 hash 值拋出 `UnknownHashError`；`verify_and_update` 只在參數過時重新 hash；預設使用 pwdlib 建議的 Argon2id。除預設案例外都注入低成本 Argon2 參數 |

`src/framework_test/unit/job/` 以離線方式測試 `framework_job`（參數化展開後共 104 個案例），為此在 `test` 依賴群組加入 `framework-job`。

| 檔案 | 案例 |
| --- | --- |
| `test_job_scheduler.py` | 註冊；排程選項；無效工作在產生任何副作用前被拒絕；排程執行的原定時間；重新啟動；手動執行、例外、遮罩、摘要長度、紀錄器失敗與 API 認證；接受英文星期，拒絕數字星期、無效 Cron 與時區 |
| `jobs/test_job_api_base.py` | 2xx、3xx、4xx、5xx 與其本文；逾時、斷線與短於 `Content-Length` 的本文註明結果未確認；hook、字元集、大小上限、URL 驗證與拒絕轉址 |
| `jobs/test_job_service_base.py` | JSON 序列化、`None`、無法序列化的結果、由子類別決定狀態、例外往外傳遞 |

`src/framework_test/unit/source/` 以離線方式測試 `framework_source.intelligence` 的模型推論 Provider（參數化展開後共 108 個案例），urllib opener 以 `FakeOpener` 取代；為此在 `test` 依賴群組加入 `framework-source`。

| 檔案 | 案例 |
| --- | --- |
| `intelligence/providers/ollama/test_src_ollama.py` | 預設只接受 loopback（IPv4、IPv6、`localhost`），拒絕私有、公開、非 http、含 query 與仿冒主機；`bol_is_loopback_only=False` 時接受私有、具名與公開 http(s) 主機，scheme、主機、query、fragment 檢查仍有效，且請求送往設定的主機；逾時與 context 大小驗證；chat 請求內容、`format`、`think` 與 `num_ctx`；成功時保留原始文字、無效回應格式、傳輸錯誤、帶內容的 HTTP 狀態與過大回應 |
| `intelligence/providers/openai_compatible/test_src_openai_compatible.py` | 預設 loopback、允許主機清單、https 要求與明確允許 insecure http；拒絕帳密、query 與 fragment；strict `json_schema`、`chat_template_kwargs`，序列化內容不含 API key；只在設定 key 時送 Bearer 標頭且錯誤中不含 key；token 數、缺少 usage、無效回應格式、傳輸錯誤與拒絕轉址 |
