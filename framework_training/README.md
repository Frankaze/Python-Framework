# Framework Training

English · [繁體中文](../docs/readme/framework_training/README.zh-TW.md)

Reusable LoRA fine-tuning package maintained by Frankaze. Requires Python 3.13
or later.

The only runtime dependency is an editable path to `framework_common`, which
has no third-party dependencies. The package root `__init__.py` is empty and
`py.typed` is included, matching the other Framework packages.

## Development

Run commands from this package directory:

```powershell
uv lock
```

This package has its own lockfile. It is not part of a uv workspace and does
not depend on any consuming application's packages. The Framework only
provides code; it never runs training, so its own environment does not need
to be synchronized.

## Dependency policy

- Base dependencies stay pure Python so that dataset synthesis can use the
  shared dataset contract without installing a training stack.
- Training libraries (PyTorch, Transformers, PEFT, TRL) will be declared in an
  optional `actual-training` extra when the training modules are added.
  Modules that need them must not be imported by the base modules.
- Consumers enable the extra only in the environment that actually trains.

## Dataset records

`dataset/record/` holds one frozen dataclass per TRL dataset type. Each record is one
JSON Lines entry; field names match TRL so records need no renaming before
training. The dataset type is identified by
`framework_common.enums.training.enum_training_data_type.EnumTrainingDataType`,
which describes the record shape, not the training method (for example,
Preference data serves DPO, ORPO and reward model training).

| Module | Class | Fields besides kind/group/meta | Typical method |
| --- | --- | --- | --- |
| `dataset_record_base.py` | `DatasetRecordBase` | Abstract base | — |
| `language_modeling_record.py` | `LanguageModelingRecord` | `messages` | SFT |
| `prompt_completion_record.py` | `PromptCompletionRecord` | `prompt`, `completion` | SFT with completion-only loss |
| `prompt_only_record.py` | `PromptOnlyRecord` | `prompt` | GRPO and other online RL |
| `preference_record.py` | `PreferenceRecord` | `prompt`, `chosen`, `rejected` | DPO, ORPO, reward model |
| `unpaired_preference_record.py` | `UnpairedPreferenceRecord` | `prompt`, `completion`, `label` | KTO |
| `stepwise_supervision_record.py` | `StepwiseSupervisionRecord` | `prompt`, `completions`, `labels` | Process reward model |

Messages use the conversational form (`role`/`content` lists), except
`StepwiseSupervisionRecord`, which TRL supports only as plain text.
`DatasetRecordBase` adds bookkeeping fields: `kind` labels the sample category
for mixing ratios and per-kind metrics, `group` keeps related samples on the
same side of the train/validation split, and `meta` stores tracing notes that
are removed before data reaches the trainer. Each record class sets the class
constant `DATA_TYPE`, so the dataset type is known before any record is parsed.
Records convert with `to_dict`, `to_json_line`, `from_dict` and
`from_json_line`; missing fields fail in the constructor. Content validation is
not implemented yet.

`LanguageModelingRecord.to_prompt_completion()` moves the final assistant
message into `completion` and keeps the earlier messages as `prompt`, so only
the answer is trained on. It keeps `kind`, `group` and a copy of `meta`, and
raises `ValueValidationFormatError` unless at least one prompt message is
followed by a final assistant message.

## Synthesis

`synthesis/synthesizer_base.py` defines `SynthesizerBase[TRecord]`, the base for
project-specific synthesizers. A synthesizer reads one data source and may
produce several kinds; consumers inject their own services and implement
`synthesize()`, which returns every record in a stable order. The base holds the
system prompt and provides internal helpers:

- `_build_prompt(str_user)`: system and user messages.
- `_build_reply(str_assistant)`: one assistant message.
- `_build_messages(str_user, str_assistant)`: the full conversation.
- `_get_template_group(str_kind, int_template_index)`: a group such as
  `champion_to_tag.tpl_02`, so held-out validation tests unseen phrasings.

Subclasses construct the record class they need, so one base serves every
dataset type. The base does not read databases, write files, use random
numbers, or split train/validation data.

## Dataset files

`dataset/function_dataset.py` is the only way datasets enter or leave disk, so
the data revision is computed in one place:

- `write_dataset(str_directory, lst_records, str_source, dic_extra=None)`:
  writes `dataset.jsonl` (UTF-8, one record per line, LF) and `manifest.json`,
  then returns the `DatasetManifest`. An existing `dataset.jsonl` is never
  overwritten; `FileExistsError` is raised instead.
- `import_dataset(str_source_file, str_directory, typ_record, dic_extra=None)`:
  parses a hand-written JSON Lines file (for example an evaluation set) as
  `typ_record`, skipping blank lines, and writes it through `write_dataset`
  with source `import:<file name>`. The hand-written file stays editable; the
  dataset directory holds the normalized copy.
- `read_dataset(str_directory, typ_record)`: reads the manifest, recomputes the
  revision from the exact file bytes and returns the manifest with the records.
  A manifest whose data type differs from `typ_record.DATA_TYPE` raises
  `DatasetDataTypeMismatchError` before parsing; changed content raises
  `DatasetRevisionMismatchError`.

A dataset holds exactly one data type and at least one record.

## Prepared datasets

`dataset/prepared_dataset.py` defines `PreparedDataset`, the records actually
fed to one training run. `PreparedDataset.from_dataset(dataset_manifest,
lst_records, int_seed, flt_validation_ratio, dic_mix_ratio=None)` builds it:

1. Converts `LanguageModeling` records with `to_prompt_completion()` and passes
   `PromptCompletion` records through; other data types raise
   `ValueValidationNotAllowedError`.
2. Splits by group separately for each kind: each kind holds out
   `round(group count x flt_validation_ratio)` groups for validation, at least
   one and leaving at least one for train. A group never crosses the split. A
   kind with fewer than two groups raises `DatasetKindGroupInsufficientError`.
3. Mixes train only: `dic_mix_ratio` maps kinds to multipliers from 0 to 1
   (unlisted kinds use 1, unknown kinds are rejected); each kind keeps
   `round(count x ratio)` records, at least one when the ratio is above 0.
   Validation keeps the source distribution.
4. Builds a `SplitManifest` whose `split_revision` hashes the final train and
   validation content.

Splitting and mixing use separate random generators derived from `int_seed`,
so changing mix ratios never changes which groups are held out. Records keep
their original order and their `meta`; the training modules remove `meta`
before data reaches the trainer, and the run directory writes the split files.
Arguments come from the caller (for example the train command after reading
the training configuration); `dataset/` does not depend on `config/`.

## Manifests

`manifest/` holds one frozen, keyword-only dataclass per JSON description
file. Each manifest records the hash of its upstream, so any exported model can
be traced back to its data:

```text
DatasetManifest ◄── SplitManifest ◄── ModelManifest ◄── ExportManifest
 data_revision       split_revision    model_id
```

| Module | Class | Describes | Written by |
| --- | --- | --- | --- |
| `manifest_base.py` | `ManifestBase` | Shared `to_dict`, `from_dict`, `write(str_file_path)`, `read(str_file_path)` | — |
| `dataset_manifest.py` | `DatasetManifest` | One dataset JSON Lines file | `write_dataset` |
| `split_manifest.py` | `SplitManifest` | The train/validation split of one training run | `PreparedDataset.from_dataset` |
| `model_manifest.py` | `ModelManifest` | A trained LoRA adapter, its base model revision, data, split, settings and environment | Pending (training) |
| `export_manifest.py` | `ExportManifest` | A merged GGUF file, its adapter, llama.cpp commit and quantization | Pending (export) |

Every manifest has `format_version` first and `create_at` (UTC `datetime`)
last. `ManifestBase` stores `datetime` fields as ISO 8601 text and Enum fields
as their values; unknown keys fail in the constructor.

`DatasetManifest` fields: `data_revision` (SHA-256 of the JSON Lines content,
so the same records in the same order give the same revision), `source`
(`synthesize:<synthesizer names>` or `import:<file name>`), `data_type`,
`record_count`, `kind_counts`, `group_counts`, and `extra` for product values
such as a prompt template version, which the Framework stores without
interpreting. `DatasetManifest.compute_revision()` is the only place the
revision is computed, and `verify(str_content)` raises
`DatasetRevisionMismatchError` when content changed. Format version 2 replaces
version 1 (`created_at`, `data_type_counts`, no `source` or `extra`), which can
no longer be read.

Errors live in `framework_common.errors.standalones.training`.

## Configuration

`config/` is pure Python and reads two TOML files with the standard library
`tomllib`. Every field is required and unknown keys are rejected, so a file
always shows the complete experiment.

| Module | Class or function | Describes |
| --- | --- | --- |
| `training_config.py` | `TrainingConfig` | One experiment: `model`, `data`, `trainer`; `compute_hash()` gives `ModelManifest.config_hash` |
| `model_config.py` | `ModelConfig` | Base model identity and revision, quantization, compute dtype, LoRA settings |
| `data_config.py` | `DataConfig` | `split_seed`, `validation_ratio`, `mix_ratio` (passed to `PreparedDataset.from_dataset`) and `max_length` |
| `trainer_config.py` | `TrainerConfig` | Training seed, learning rate and schedule, epochs, batch size, gradient accumulation, warmup, gradient checkpointing, evaluation and save schedule |
| `machine_config.py` | `MachineConfig` | This machine's `models_directory`, `datasets_directory`, `runs_directory` |
| `function_config.py` | `read_training_config(str_file_path)`, `read_machine_config(str_file_path)` | Read, convert and validate the TOML files |

`training.toml` holds the experiment and belongs in version control:

```toml
[model]
base_model = "Qwen/Qwen3.5-2B"
base_model_revision = "<commit>"
quantization = "nf4"                 # none, int8, nf4, fp4
double_quantization = true           # 4-bit quantization only
compute_dtype = "bfloat16"           # float32, float16, bfloat16
lora_r = 16
lora_alpha = 32
lora_dropout = 0.05
lora_target_modules = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]

[data]
split_seed = 42
validation_ratio = 0.34
mix_ratio = { counter = 0.5 }        # may be {}
max_length = 512                     # tokens; the trainer truncates

[trainer]
seed = 42
learning_rate = 2e-4
learning_rate_scheduler = "cosine"   # transformers scheduler type names
learning_rate_scheduler_options = {} # extra arguments some schedules need
num_epochs = 2
batch_size = 1
gradient_accumulation_steps = 8
warmup_ratio = 0.05
gradient_checkpointing = true
eval_steps = 50
save_steps = 50
logging_steps = 10                   # not hashed
save_total_limit = 3                 # not hashed
```

`local.toml` holds machine paths, stays out of version control, and has no
sections:

```toml
models_directory = 'D:\HuggingFace\Models'
datasets_directory = 'D:\Workspace\datasets'
runs_directory = 'D:\Workspace\runs'
```

The base model loads from `models_directory` joined with the last segment of
`base_model`. `TrainingConfig.compute_hash()` is the SHA-256 of canonical JSON
(sorted keys, Enum values, a hash format version) without machine paths and
without fields marked as observation only (`logging_steps`,
`save_total_limit`), so the same experiment gives the same hash on every
machine. Changing batch size or gradient accumulation changes the hash.
Validation raises the `framework_common.errors.standalones.validation` errors.
The quantization, compute dtype and learning rate scheduler Enums live in
`framework_common.enums.training`.

## Commands

`cli/` holds one module per command. Each `run_<name>_command()` parses its
arguments (defaulting to the process arguments), returns a process exit code,
and leaves logging configuration to the consuming entry point. Consumers write
a thin entry function that configures logging, supplies project-specific
parts, and calls the Framework command; the Framework declares no
`[project.scripts]` of its own.

| Module | Function | Arguments | Status |
| --- | --- | --- | --- |
| `synthesize_command.py` | `run_synthesize_command(fnc_create_synthesizers, dic_extra=None)` | `--out` | Implemented: runs the supplied synthesizers, writes the dataset with the synthesizer names as source and `dic_extra` in the manifest, prints a summary |
| `train_command.py` | `run_train_command()` | `--config` | Placeholder: parses arguments, logs an error and returns 1 |
| `evaluate_command.py` | `run_evaluate_command()` | `--run` | Placeholder |
| `export_command.py` | `run_export_command()` | `--run` | Placeholder |

`fnc_create_synthesizers` is a callback supplied by the consumer; it builds the
synthesizers and their services, so the Framework never knows about project
databases. The train, evaluate and export modules must not import the
`actual-training` extra at module level when they are implemented.

## Current scope

Training, evaluation, and export implementations are pending design and will
be added step by step.
