# Framework Source

English · [繁體中文](../docs/i18n/readme/framework_source/README.zh-TW.md)

Shared configuration for external data sources. Requires Python 3.13 or later
and has no third-party runtime dependencies.

```python
from framework_source.data.source_data_base import SourceDataBase
from framework_source.source_base import SourceBase
```

`SourceBase` exposes a read-only `timeout` (30 seconds by default).
`SourceDataBase` extends it with a read-only `request_interval` (1 second by
default). Website clients apply these settings when sending requests.
Applications maintain site-specific clients, parsers and source models.

Model providers inherit `timeout` through `SourceModelProviderBase` and have
no request interval. Both built-in providers default to 10 seconds.

## Model inference providers

`intelligence/` holds product-neutral AI model inference providers. Import each
class from its defining module; the `__init__.py` files stay empty.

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

| Module | Holds |
| --- | --- |
| `intelligence/models/sm_model_inference.py` | `SmModelMessage`, `SmModelInferenceRequest` (model, messages, optional JSON Schema, temperature, max tokens, optional `EnumModelThinkingMode`) and `SmModelInferenceResponse` (answer, finish reason, token counts and the exact raw request and response texts) |
| `intelligence/providers/source_model_provider_base.py` | `SourceModelProviderBase(SourceBase, ABC)`: abstract `model_provider`, `serialize_request()` and async `infer()`; providers do not choose models, build prompts or write logs |
| `intelligence/providers/ollama/src_ollama.py` | `SrcOllama` calls Ollama `POST /api/chat` without streaming; the thinking mode maps to `think`, the schema to `format`, and `int_num_ctx` to `options.num_ctx` |
| `intelligence/providers/openai_compatible/src_openai_compatible.py` | `SrcOpenAiCompatible` calls `POST /v1/chat/completions` (SGLang, vLLM, llama-server); the schema becomes a strict `json_schema` response format and the thinking mode goes to `chat_template_kwargs.enable_thinking` |

Both providers use only the standard library (urllib on a worker thread),
refuse every HTTP redirect, read at most 1 MiB of response and raise the nested
errors of `framework_common.errors.containers.model_inference_error.ModelInferenceError`,
keeping the raw response text when one arrived.

Host rules:

- `SrcOllama(str_base_url, flt_timeout=10.0, int_num_ctx=None, *, bol_is_loopback_only=True)`
  accepts only `localhost` and loopback IP literals by default, so data never
  leaves the machine. Pass `bol_is_loopback_only=False` to accept any http(s) host,
  such as an Ollama container on a private network; the scheme, host, query and
  fragment checks still apply. The read-only `is_loopback_only` property reports
  the setting.
- `SrcOpenAiCompatible` accepts only loopback hosts without
  `set_str_allowed_hosts`; with it, only the listed hosts. Non-loopback hosts
  need https unless `bol_allow_insecure_http=True`. URLs with user credentials
  are rejected, and `str_api_key` is sent only in the `Authorization` header.

Prompts, model choice, request logging and product settings stay in the
application.
