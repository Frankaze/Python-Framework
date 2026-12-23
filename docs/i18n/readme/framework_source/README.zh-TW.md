# Framework Source

[English](../../../../framework_source/README.md) · 繁體中文

提供外部資料來源的共用設定，需要 Python 3.13 以上，執行期不需要第三方套件。

```python
from framework_source.data.source_data_base import SourceDataBase
from framework_source.source_base import SourceBase
```

`SourceBase` 提供唯讀的 `timeout`，預設 30 秒。`SourceDataBase` 繼承它並新增唯讀的 `request_interval`，預設 1 秒。網站用戶端負責發送請求與套用間隔，應用程式維護各網站的用戶端、解析器與來源模型。

模型推論來源透過 `SourceModelProviderBase` 繼承 `timeout`，沒有請求間隔設定。兩個內建推論來源的逾時預設均為 10 秒。

## 模型推論 Provider

`intelligence/` 存放與產品無關的 AI 模型推論 Provider。類別一律從定義模組直接匯入，`__init__.py` 保持空白。

```python
from framework_source.intelligence.models.sm_model_inference import (
    SmModelInferenceRequest,
    SmModelInferenceResponse,
    SmModelMessage,
)
from framework_source.intelligence.providers.source_model_provider_base import (
    SourceModelProviderBase,
)
from framework_source.intelligence.providers.ollama.src_ollama import SrcOllama
from framework_source.intelligence.providers.openai_compatible.src_openai_compatible import (
    SrcOpenAiCompatible,
)
```

| 模組 | 內容 |
| --- | --- |
| `intelligence/models/sm_model_inference.py` | `SmModelMessage`、`SmModelInferenceRequest`（模型、訊息、選填 JSON Schema、temperature、最大 token 數、選填 `EnumModelThinkingMode`）與 `SmModelInferenceResponse`（回答、結束原因、token 數及原始請求與回應文字） |
| `intelligence/providers/source_model_provider_base.py` | `SourceModelProviderBase(SourceBase, ABC)`：抽象的 `model_provider`、`serialize_request()` 與非同步 `infer()`；Provider 不選模型、不組 prompt、不寫日誌 |
| `intelligence/providers/ollama/src_ollama.py` | `SrcOllama` 以非串流方式呼叫 Ollama `POST /api/chat`；思考模式對應 `think`，schema 對應 `format`，`int_num_ctx` 對應 `options.num_ctx` |
| `intelligence/providers/openai_compatible/src_openai_compatible.py` | `SrcOpenAiCompatible` 呼叫 `POST /v1/chat/completions`（SGLang、vLLM、llama-server）；schema 轉為 strict `json_schema` 回應格式，思考模式寫入 `chat_template_kwargs.enable_thinking` |

兩個 Provider 只用標準函式庫（在 worker thread 執行 urllib），一律拒絕 HTTP 轉址、回應最多讀取 1 MiB，失敗時拋出 `framework_common.errors.containers.model_inference_error.ModelInferenceError` 的巢狀錯誤，並在有回應時保留原始回應文字。

主機規則：

- `SrcOllama(str_base_url, flt_timeout=10.0, int_num_ctx=None, *, bol_is_loopback_only=True)` 預設只接受 `localhost` 與 loopback IP，資料不離開本機。傳入 `bol_is_loopback_only=False` 時接受任何 http(s) 主機（例如私有網路上的 Ollama 容器），scheme、主機、query 與 fragment 檢查仍然有效；唯讀屬性 `is_loopback_only` 回報目前設定。
- `SrcOpenAiCompatible` 未設定 `set_str_allowed_hosts` 時只接受 loopback；設定後只接受清單內主機。非 loopback 主機須使用 https，除非 `bol_allow_insecure_http=True`。含使用者帳密的 URL 會被拒絕，`str_api_key` 只放在 `Authorization` 標頭。

Prompt、模型選擇、請求日誌與產品設定仍由應用程式維護。
