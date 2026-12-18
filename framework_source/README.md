# Framework Source

English · [繁體中文](../docs/readme/framework_source/README.zh-TW.md)

Shared configuration for external data sources. Requires Python 3.13 or later
and has no third-party runtime dependencies.

```python
from framework_source.source_base import SourceBase
```

`SourceBase` remains in `framework_source/source_base.py`, matching applications
that keep their shared source base at the package root, alongside source groups
such as `data/` and `intelligence/`. No empty source groups are created here.

`SourceBase` exposes read-only `timeout` and `request_interval` properties,
defaulting to 30.0 and 1.0 seconds respectively. It stores these settings without
opening connections, sending requests, or enforcing request timing. Concrete
source clients are responsible for applying them.

Applications can subclass `SourceBase` for application-wide behavior before
implementing their concrete sources. Website-specific clients, parsers, and
source models remain in the application.

## Model inference providers

`intelligence/` holds product-neutral AI model inference providers. Import each
class from its defining module; the `__init__.py` files stay empty.

```python
from framework_source.intelligence.models.sm_model_inference import (
    SmModelInferenceRequest,
    SmModelInferenceResponse,
    SmModelMessage,
)
from framework_source.intelligence.providers.model_provider_base import (
    ModelProviderBase,
)
from framework_source.intelligence.providers.ollama.src_ollama import SrcOllama
from framework_source.intelligence.providers.openai_compatible.src_openai_compatible import (
    SrcOpenAiCompatible,
)
```

| Module | Holds |
| --- | --- |
| `intelligence/models/sm_model_inference.py` | `SmModelMessage`, `SmModelInferenceRequest` (model, messages, optional JSON Schema, temperature, max tokens, optional `EnumModelThinkingMode`) and `SmModelInferenceResponse` (answer, finish reason, token counts and the exact raw request and response texts) |
| `intelligence/providers/model_provider_base.py` | `ModelProviderBase(SourceBase)`: abstract `model_provider`, `serialize_request()` and async `infer()`; providers do not choose models, build prompts or write logs |
| `intelligence/providers/ollama/src_ollama.py` | `SrcOllama` calls Ollama `POST /api/chat` without streaming; the thinking mode maps to `think`, the schema to `format`, and `int_num_ctx` to `options.num_ctx` |
| `intelligence/providers/openai_compatible/src_openai_compatible.py` | `SrcOpenAiCompatible` calls `POST /v1/chat/completions` (SGLang, vLLM, llama-server); the schema becomes a strict `json_schema` response format and the thinking mode goes to `chat_template_kwargs.enable_thinking` |

Both providers use only the standard library (urllib on a worker thread),
refuse every HTTP redirect, read at most 1 MiB of response and raise the nested
errors of `framework_common.errors.containers.model_inference_error.ModelInferenceError`,
keeping the raw response text when one arrived.

Host rules:

- `SrcOllama(str_base_url, flt_timeout=10.0, int_num_ctx=None, *, bol_loopback_only=True)`
  accepts only `localhost` and loopback IP literals by default, so data never
  leaves the machine. Pass `bol_loopback_only=False` to accept any http(s) host,
  such as an Ollama container on a private network; the scheme, host, query and
  fragment checks still apply. The read-only `loopback_only` property reports
  the setting.
- `SrcOpenAiCompatible` accepts only loopback hosts without
  `set_str_allowed_hosts`; with it, only the listed hosts. Non-loopback hosts
  need https unless `bol_allow_insecure_http=True`. URLs with user credentials
  are rejected, and `str_api_key` is sent only in the `Authorization` header.

Prompts, model choice, request logging and product settings stay in the
application.
