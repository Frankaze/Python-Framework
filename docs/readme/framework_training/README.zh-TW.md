# Framework Training

[English](../../../framework_training/README.md) · 繁體中文

由 Frankaze 維護的可重用 LoRA 微調套件，需要 Python 3.13 以上。執行期只透過可編輯路徑依賴 `framework_common`。套件根目錄有空的 `__init__.py` 與 `py.typed`。

## 開發

在此套件目錄執行：

```powershell
uv lock
```

此套件有自己的鎖定檔，獨立於 uv workspace 與應用程式套件。Framework 提供程式碼，訓練由消費端執行，Framework 自己的環境不需為此同步。

## 依賴規則

資料合成依賴維持純 Python。加入真正的訓練模組時，PyTorch、Transformers、PEFT、TRL 會放在選用的 `actual-training` extra。基礎模組勿匯入使用它的模組，消費端只在實際訓練的環境啟用。

## 資料集紀錄

`dataset/record/` 為每種 TRL 資料集定義一個 frozen dataclass。每筆為一行 JSON Lines，欄位沿用 TRL。`EnumTrainingDataType` 描述紀錄形狀，例如 Preference 可用於 DPO、ORPO 或 reward model。

| 模組 | 類別 | 其他欄位 | 常見用途 |
| --- | --- | --- | --- |
| `dataset_record_base.py` | `DatasetRecordBase` | 抽象基底 | — |
| `language_modeling_record.py` | `LanguageModelingRecord` | `messages` | SFT |
| `prompt_completion_record.py` | `PromptCompletionRecord` | `prompt`、`completion` | 只對回答計算 loss 的 SFT |
| `prompt_only_record.py` | `PromptOnlyRecord` | `prompt` | GRPO 等線上強化學習 |
| `preference_record.py` | `PreferenceRecord` | `prompt`、`chosen`、`rejected` | DPO、ORPO、reward model |
| `unpaired_preference_record.py` | `UnpairedPreferenceRecord` | `prompt`、`completion`、`label` | KTO |
| `stepwise_supervision_record.py` | `StepwiseSupervisionRecord` | `prompt`、`completions`、`labels` | Process reward model |

訊息使用 `role`／`content` 清單，`StepwiseSupervisionRecord` 依 TRL 採純文字。`kind` 為樣本分類，供混合比例和個別指標使用。`group` 讓相依樣本留在同一切分側。`meta` 保存追蹤資訊並於送抵 trainer 前移除。類別常數 `DATA_TYPE` 可在解析前取得類型。以 `to_dict`、`to_json_line`、`from_dict`、`from_json_line` 轉換。缺少必填欄位會在建構時失敗，內容驗證待實作。

`LanguageModelingRecord.to_prompt_completion()` 將最後一則 assistant 訊息移到 `completion`，之前的訊息成為 `prompt`，只訓練回答。保留 `kind`、`group` 及 `meta` 副本。若沒有至少一則 prompt 接著最後一則 assistant 訊息，會拋出 `ValueValidationFormatError`。

## 合成

`SynthesizerBase[TRecord]` 位於 `synthesis/synthesizer_base.py`。每個合成器讀取一個來源，可產生多種 `kind`。消費端注入所需服務並實作 `synthesize()`，以穩定順序回傳紀錄。基底持有 system prompt，並提供 `_build_prompt`、`_build_reply`、`_build_messages` 及 `_get_template_group`。像 `champion_to_tag.tpl_02` 的 group 可讓驗證集測試保留的問法。資料來源、檔案、隨機操作與切分由其他層負責。

## 資料集檔案

統一經 `dataset/function_dataset.py` 讀寫，以同一套方式計算 revision。一份資料集至少一筆、只含一種資料類型。

- `write_dataset(str_directory, lst_records, str_source, dic_extra=None)` 寫入 UTF-8、LF 的 `dataset.jsonl` 及 `manifest.json`，回傳 `DatasetManifest`。已有 `dataset.jsonl` 時拋出 `FileExistsError`。
- `import_dataset(str_source_file, str_directory, typ_record, dic_extra=None)` 解析手寫 JSON Lines，略過空白行，再以 `import:<file name>` 寫出正規化副本。手寫來源可繼續編輯。
- `read_dataset(str_directory, typ_record)` 讀 manifest，以原始位元組重算 revision，回傳 manifest 與紀錄。類型不同在解析前拋出 `DatasetDataTypeMismatchError`，內容異動拋出 `DatasetRevisionMismatchError`。

## 訓練用資料集

`PreparedDataset.from_dataset(dataset_manifest, lst_records, int_seed, flt_validation_ratio, dic_mix_ratio=None)` 準備單次訓練資料。

1. 將 LanguageModeling 轉為 PromptCompletion，原有 PromptCompletion 原樣使用，其餘會拋出 `ValueValidationNotAllowedError`。
2. 各 kind 按 group 切分。驗證側保留 `round(group count x flt_validation_ratio)` 組，兩側至少各一組，同組只在一側。少於兩組拋出 `DatasetKindGroupInsufficientError`。
3. 只對訓練集套用 `dic_mix_ratio`。倍率為 0 到 1，未列的 kind 用 1，未知 kind 會拒絕。取 `round(count x ratio)` 筆，倍率大於零時至少保留一筆。驗證集保留原分布。
4. 產生 `SplitManifest`，`split_revision` 根據最終訓練和驗證內容計算。

切分和混合使用由同一 seed 衍生的獨立亂數產生器，改混合比例不影響驗證分組。保留紀錄的原始順序和 `meta`。訓練模組在送 trainer 前移除 `meta`，run 目錄寫入切分檔。參數由呼叫者傳入，`dataset/` 不依賴 `config/`。

## Manifest

`manifest/` 為每種 JSON 描述檔定義 keyword-only frozen dataclass。上游雜湊可追溯匯出模型到資料。

```text
DatasetManifest ◄── SplitManifest ◄── ModelManifest ◄── ExportManifest
 data_revision       split_revision    model_id
```

| 類別 | 描述 | 寫入者 |
| --- | --- | --- |
| `ManifestBase` | 共用 `to_dict`、`from_dict`、`write`、`read` | — |
| `DatasetManifest` | 單份 JSON Lines 資料集 | `write_dataset` |
| `SplitManifest` | 單次訓練的切分 | `PreparedDataset.from_dataset` |
| `ModelManifest` | LoRA adapter、基礎模型 revision、資料、切分、設定和環境 | 訓練功能待實作 |
| `ExportManifest` | 合併過的 GGUF、adapter、llama.cpp commit 和量化 | 匯出功能待實作 |

各 manifest 以 `format_version` 開頭，以 UTC `create_at` 結尾。datetime 存 ISO 8601，Enum 存值。未知 key 會在建構時失敗。

`DatasetManifest` 帶有 `data_revision`（JSON Lines 的 SHA-256）、`source`（`synthesize:<synthesizer names>` 或 `import:<file name>`）、`data_type`、`record_count`、`kind_counts`、`group_counts` 和 `extra`。`extra` 供產品存放如 prompt 版本的資料。Revision 統一由 `compute_revision()` 計算，`verify(str_content)` 偵測異動時會拋出 `DatasetRevisionMismatchError`。第 2 版已取代使用 `created_at` 和 `data_type_counts` 的第 1 版，第 1 版無法讀取。訓練錯誤位於 `framework_common.errors.standalones.training`。

## 指令

`cli/` 每個指令一個模組。`run_<name>_command()` 解析參數並回傳結束碼，消費端入口設置日誌與專案配置。Framework 不宣告自己的 `[project.scripts]`。

| 模組與函式 | 參數 | 狀態 |
| --- | --- | --- |
| `synthesize_command.py` 的 `run_synthesize_command(fnc_create_synthesizers, dic_extra=None)` | `--out` | 執行所提供的合成器、寫入資料集和 manifest、輸出摘要 |
| `train_command.py` 的 `run_train_command()` | `--config` | 解析後記錄錯誤並回傳 1 |
| `evaluate_command.py` 的 `run_evaluate_command()` | `--run` | 骨架 |
| `export_command.py` 的 `run_export_command()` | `--run` | 骨架 |

消費端的 `fnc_create_synthesizers` 建立合成器及其服務。訓練、評估和匯出模組實作時應延後載入 `actual-training` 的依賴。

## 目前範圍

訓練、評估和匯出功能仍待設計及逐步實作。
