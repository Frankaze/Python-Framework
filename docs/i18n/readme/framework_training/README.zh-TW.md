# Framework Training

[English](../../../../framework_training/README.md) · 繁體中文

由 Frankaze 維護的可重用 LoRA 微調套件，需要 Python 3.13 以上。執行期只透過可編輯路徑依賴 `framework_common`。套件根目錄有空的 `__init__.py` 與 `py.typed`。

## 開發

在此套件目錄執行：

```powershell
uv lock
```

此套件有自己的鎖定檔，獨立於 uv workspace 與應用程式套件。Framework 提供程式碼，訓練由消費端執行，Framework 自己的環境不需為此同步。

## 依賴規則

資料合成依賴維持純 Python。加入真正的訓練模組時，PyTorch、Transformers、PEFT、TRL 會放在選用的 `actual-training` extra。基礎模組勿匯入使用它的模組，消費端只在實際訓練的環境啟用。

## 資料夾結構

第一層依訓練的四個步驟分資料夾，另加一個共用資料夾：

```text
framework_training/
├── synthesis/    synthesizer_base, synthesize_command
├── training/     prepared_dataset, split_manifest, train_command
├── evaluation/   evaluate_command
├── export/       export_manifest, export_command
└── shared/
    ├── dataset/   record/, function_dataset, dataset_manifest
    ├── manifest/  manifest_base, model_manifest
    ├── config/    訓練與本機設定
    ├── model/     function_base_model
    └── run/       run_directory
```

- 只有一個步驟使用的程式放在該步驟；兩個以上步驟使用的放 `shared/`。
- 步驟只引用 `shared/`，步驟之間互不引用。
- `shared/` 不引用任何步驟。

## 資料集紀錄

`shared/dataset/record/` 為每種 TRL 資料集定義一個 frozen dataclass。每筆為一行 JSON Lines，欄位沿用 TRL。`EnumTrainingDataType` 描述紀錄形狀，例如 Preference 可用於 DPO、ORPO 或 reward model。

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

統一經 `shared/dataset/function_dataset.py` 讀寫，以同一套方式計算 revision。一份資料集至少一筆、只含一種資料類型。

- `write_dataset(str_directory, lst_records, str_source, dic_extra=None)` 寫入 UTF-8、LF 的 `dataset.jsonl` 及 `manifest.json`，回傳 `DatasetManifest`。已有 `dataset.jsonl` 時拋出 `FileExistsError`。
- `import_dataset(str_source_file, str_directory, typ_record, dic_extra=None)` 解析手寫 JSON Lines，略過空白行，再以 `import:<file name>` 寫出正規化副本。手寫來源可繼續編輯。
- `read_dataset_manifest(str_directory)` 只讀 `manifest.json`，讓呼叫者先得知資料類型再選紀錄類別。
- `read_dataset(str_directory, typ_record)` 讀 manifest，以原始位元組重算 revision，回傳 manifest 與紀錄。類型不同在解析前拋出 `DatasetDataTypeMismatchError`，內容異動拋出 `DatasetRevisionMismatchError`。

## 訓練用資料集

`training/prepared_dataset.py` 的 `PreparedDataset.from_dataset(dataset_manifest, lst_records, int_seed, flt_validation_ratio, dic_mix_ratio=None)` 準備單次訓練資料。

1. 將 LanguageModeling 轉為 PromptCompletion，原有 PromptCompletion 原樣使用，其餘會拋出 `ValueValidationNotAllowedError`。
2. 各 kind 按 group 切分。驗證側保留 `round(group count x flt_validation_ratio)` 組，兩側至少各一組，同組只在一側。少於兩組拋出 `DatasetKindGroupInsufficientError`。
3. 只對訓練集套用 `dic_mix_ratio`。倍率為 0 到 1，未列的 kind 用 1，未知 kind 會拒絕。取 `round(count x ratio)` 筆，倍率大於零時至少保留一筆。至少要有一個 kind 大於 0，訓練集不會是空的。驗證集保留原分布。
4. 產生 `SplitManifest`，`split_revision` 根據最終訓練和驗證內容計算。

切分和混合使用由同一 seed 衍生的獨立亂數產生器，改混合比例不影響驗證分組。保留紀錄的原始順序和 `meta`。訓練模組在送 trainer 前移除 `meta`。`DIC_TYP_RECORD_BY_DATA_TYPE` 列出支援的資料類型及讀取它的紀錄類別。參數由呼叫者傳入，`PreparedDataset` 不自行讀取設定。

`write(run_directory)` 在 run 的 `train/` 先寫 `train.jsonl`、`validation.jsonl`（UTF-8、LF、含 `meta`，與計算 `split_revision` 的內容完全相同），最後寫 `split.json`，因此有 `split.json` 就代表兩份資料檔已完整。三個檔案任一已存在時，在寫入任何檔案前拋出 `FileExistsError`。從 run 讀回 PreparedDataset 等有步驟需要時才實作。

## Manifest

每種 JSON 描述檔是一個 keyword-only frozen dataclass，放在寫入它的步驟；多個步驟會讀取的放 `shared/`。上游雜湊可追溯匯出模型到資料。

```text
DatasetManifest ◄── SplitManifest ◄── ModelManifest ◄── ExportManifest
 data_revision       split_revision    model_id
```

| 模組 | 類別 | 描述 | 寫入者 |
| --- | --- | --- | --- |
| `shared/manifest/manifest_base.py` | `ManifestBase` | 共用 `to_dict`、`from_dict`、`write`、`read` | — |
| `shared/dataset/dataset_manifest.py` | `DatasetManifest` | 單份 JSON Lines 資料集 | `write_dataset` |
| `training/split_manifest.py` | `SplitManifest` | 單次訓練的切分 | `PreparedDataset.from_dataset` |
| `shared/manifest/model_manifest.py` | `ModelManifest` | LoRA adapter、基礎模型 revision、資料、切分、設定和環境 | 訓練功能待實作 |
| `export/export_manifest.py` | `ExportManifest` | 合併過的 GGUF、adapter、llama.cpp commit 和量化 | 匯出功能待實作 |

各 manifest 以 `format_version` 開頭，以 UTC `create_at` 結尾。datetime 存 ISO 8601，Enum 存值。未知 key 會在建構時失敗。`write` 不覆寫既有檔案，會拋出 `FileExistsError`。

`DatasetManifest` 帶有 `data_revision`（JSON Lines 的 SHA-256）、`source`（`synthesize:<synthesizer names>` 或 `import:<file name>`）、`data_type`、`record_count`、`kind_counts`、`group_counts` 和 `extra`。`extra` 供產品存放如 prompt 版本的資料。Revision 統一由 `compute_revision()` 計算，`verify(str_content)` 偵測異動時會拋出 `DatasetRevisionMismatchError`。第 2 版已取代使用 `created_at` 和 `data_type_counts` 的第 1 版，第 1 版無法讀取。訓練錯誤位於 `framework_common.errors.standalones.training`。

## 設定

`shared/config/` 為純 Python，以標準函式庫 `tomllib` 讀取兩份 TOML。所有欄位必填，未知 key 會被拒絕，讓一份檔案就能看到完整實驗。

| 模組 | 類別或函式 | 描述 |
| --- | --- | --- |
| `training_config.py` | `TrainingConfig` | 單次實驗：`model`、`data`、`trainer`；`compute_hash()` 產生 `ModelManifest.config_hash` |
| `model_config.py` | `ModelConfig` | 基模名稱與 revision、量化、計算精度、LoRA 設定 |
| `data_config.py` | `DataConfig` | `split_seed`、`validation_ratio`、`mix_ratio`（傳給 `PreparedDataset.from_dataset`）、`max_length` 與 `chat_template_options` |
| `trainer_config.py` | `TrainerConfig` | 訓練 seed、學習率與排程、epoch、batch size、梯度累積、warmup、gradient checkpointing、評估與存檔間隔 |
| `machine_config.py` | `MachineConfig` | 本機的 `models_directory`、`datasets_directory`、`runs_directory`；`get_base_model_directory(str_base_model)` |
| `function_config.py` | `read_training_config(str_file_path)`、`read_machine_config(str_file_path)` | 讀取、轉換並驗證 TOML |

`training.toml` 描述實驗並納入版控，完整範例見英文版。`local.toml` 存放本機路徑、不納入版控、不分 section。基模由所有專案共用且只讀取，資料集與 run 屬於單一專案：

```toml
models_directory = 'D:\HuggingFace\Models'
datasets_directory = '<data root>\ILeague\datasets'
runs_directory = '<data root>\ILeague\runs'
```

`MachineConfig.get_base_model_directory()` 以 `models_directory` 加上 `base_model` 最後一段組出基模路徑，保留原大小寫（`Qwen3.5-2B`）；run ID 則使用小寫。`TrainingConfig.compute_hash()` 對 canonical JSON（排序 key、Enum 取值、含 hash 格式版本）計算 SHA-256，不含本機路徑，也不含只供觀察的欄位（`logging_steps`、`save_total_limit`），因此同一實驗在每台電腦得到相同 hash。改 batch size 或梯度累積會改變 hash。驗證錯誤使用 `framework_common.errors.standalones.validation`；量化、計算精度、學習率排程、模型架構與 LoRA 目標模組的 Enum 位於 `framework_common.enums.training`。`EnumTrainingModelArchitecture` 的值是基模 `config.json` 的 `model_type`（`qwen3`、`qwen3_5`）。`EnumTrainingLoraTargetModule` 每個成員都帶有包含它的架構，寫法同 `EnumCurrency` 帶貨幣類型：共 12 個 Qwen3.5 文字線性層，其中 7 個 Qwen3 也有。只收錄實際訓練過的架構；加入新架構時，共用的名稱補上標記，沒有的才新增成員。

`shared/model/function_base_model.py` 的 `verify_base_model_revision(str_directory, str_expected_revision)` 檢查基模版本。`hf download --revision <commit> --local-dir <directory>` 會在 `.cache/huggingface/download/` 為每個下載檔寫一個 `.metadata`，第一行是來源 commit。所有檔案都記錄 `base_model_revision` 才通過；沒有這些檔案時拋出 `FileNotFoundError` 並附上下載指令，commit 不同或不一致時拋出 `BaseModelRevisionMismatchError`。`verify_chat_template_options(str_directory, dic_options)` 檢查 `chat_template_options` 的每個名稱都以完整單字出現在基模的 `chat_template.jinja`，因為 `apply_chat_template` 會靜默忽略模板沒用到的變數；找不到時拋出 `ValueValidationError`。名稱屬於模板而非框架，所以用字串而不用 Enum。Qwen3.5 的 4B、9B 預設開啟思考，資料不含推理內容時需設 `enable_thinking = false`。`verify_lora_target_modules(str_directory, tpl_enm_modules)` 從 `config.json` 讀取架構，不載入權重；架構未知或不含某模組時拋出 `ValueValidationNotAllowedError` 並附上允許值。

## Run 資料夾

`shared/run/run_directory.py` 的 `RunDirectory` 定義單次訓練所有檔案的位置。Run 位於 `<runs_directory>/<run_id>`：

```text
<時間>-<基模>-<專案>-<範圍>-<檢核碼>
20261220-2130-qwen3.5-2b-ileague-bp-recommend-a0957350
```

| 部分 | 來源 |
| --- | --- |
| 時間 | 本地時間 `YYYYMMDD-HHmm` |
| 基模 | `ModelConfig.base_model` 最後一段，轉小寫 |
| 專案 | 消費端提供，例如 `ileague` |
| 範圍 | 資料集名稱，依用途命名，例如 `bp-recommend`；內容由 `kind_counts` 與 `data_revision` 追蹤 |
| 檢核碼 | `RunDirectory.compute_input_hash(config_hash, data_revision)` 前 8 碼，設定或資料改變都會改變 |

專案與範圍為 1 到 40 個小寫英文、數字與連字號；基模部分另允許點。Run ID 同時是該次訓練 adapter 的 `model_id`。

`RunDirectory.create(...)` 建立 run 資料夾，已存在時拋出 `FileExistsError`；`RunDirectory.open(...)` 開啟既有 run。各步驟寫入自己的子資料夾，檔名在實作寫入程式時才加入：

```text
<run_id>/
└── train/
    ├── config.toml        訓練 TOML 的副本
    ├── split.json         SplitManifest
    ├── train.jsonl
    └── validation.jsonl
```

`evaluations/` 與 `exports/` 待評估與匯出實作後加入。此類別只組路徑並建立 run 資料夾，內容由各檔案的擁有者寫入。基模檔案只讀不寫。

## 指令

各步驟資料夾放自己的指令模組。`run_<name>_command()` 解析參數並回傳結束碼，消費端入口設置日誌與專案配置。Framework 不宣告自己的 `[project.scripts]`。

| 模組與函式 | 參數 | 狀態 |
| --- | --- | --- |
| `synthesis/synthesize_command.py` 的 `run_synthesize_command(fnc_create_synthesizers, dic_extra=None)` | `--out` | 執行所提供的合成器、寫入資料集和 manifest、輸出摘要 |
| `training/train_command.py` 的 `run_train_command(str_project)` | `--config`、`--machine`、`--dataset` | 已實作 run 準備；訓練待實作，準備完成後回傳 1 |
| `evaluation/evaluate_command.py` 的 `run_evaluate_command()` | `--run` | 骨架 |
| `export/export_command.py` 的 `run_export_command()` | `--run` | 骨架 |

消費端的 `fnc_create_synthesizers` 建立合成器及其服務。

`run_train_command` 的專案名稱（例如 `ileague`）由消費端傳入。`--config` 為 `training.toml`，`--machine` 為 `local.toml`，`--dataset` 為 `datasets_directory` 下的資料夾名稱，同時是 run 的範圍。流程：

1. 依 run 範圍規則檢查資料集名稱，再讀取兩份設定。
2. 確認基模資料夾存在、下載紀錄的 revision 等於 `base_model_revision`，對話模板用到每個 `chat_template_options` 名稱，且架構包含每個 `lora_target_modules` 名稱。
3. 讀 dataset manifest，依資料類型選紀錄類別，讀取並驗證資料集，再依 `[data]` 切分。
4. 以 `TrainingConfig.compute_hash()` 與 `data_revision` 建立 run 資料夾。
5. 將 `training.toml` 原樣複製為 `train/config.toml`，並寫出切分結果。

第 1 到 3 步失敗不會留下 run 資料夾；第 4 步之後失敗會保留 run 資料夾並記錄路徑。載入基模與訓練之後隨 `actual-training` 加入。

訓練、評估和匯出模組實作時應延後載入 `actual-training` 的依賴。

## 目前範圍

訓練、評估和匯出功能仍待設計及逐步實作。
