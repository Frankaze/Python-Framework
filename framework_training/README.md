# Framework Training

English · [繁體中文](../docs/i18n/readme/framework_training/README.zh-TW.md)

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

## Layout

The top-level folders follow the four training steps, plus one folder for
code that more than one step uses:

```text
framework_training/
├── synthesis/    synthesizer_base, synthesize_command
├── training/     prepared_dataset, split_manifest, train_command
├── evaluation/   evaluate_command
├── export/       export_manifest, export_command
└── shared/
    ├── dataset/   record/, function_dataset, dataset_manifest
    ├── manifest/  manifest_base, model_manifest
    ├── config/    training and machine configuration
    ├── model/     function_base_model
    └── run/       run_directory
```

- Code used by one step lives in that step's folder; code used by two or more
  steps lives in `shared/`.
- Steps import from `shared/` only, never from another step.
- `shared/` never imports from a step.

## Dataset records

`shared/dataset/record/` holds one frozen dataclass per TRL dataset type. Each record is one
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

`shared/dataset/function_dataset.py` is the only way datasets enter or leave disk, so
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
- `read_dataset_manifest(str_directory)`: reads only `manifest.json`, so a
  caller can learn the data type before choosing the record class.
- `read_dataset(str_directory, typ_record)`: reads the manifest, recomputes the
  revision from the exact file bytes and returns the manifest with the records.
  A manifest whose data type differs from `typ_record.DATA_TYPE` raises
  `DatasetDataTypeMismatchError` before parsing; changed content raises
  `DatasetRevisionMismatchError`.

A dataset holds exactly one data type and at least one record.

## Prepared datasets

`training/prepared_dataset.py` defines `PreparedDataset`, the records actually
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
   At least one kind must stay above 0, so train is never empty. Validation
   keeps the source distribution.
4. Builds a `SplitManifest` whose `split_revision` hashes the final train and
   validation content.

Splitting and mixing use separate random generators derived from `int_seed`,
so changing mix ratios never changes which groups are held out. Records keep
their original order and their `meta`; the training modules remove `meta`
before data reaches the trainer. `DIC_TYP_RECORD_BY_DATA_TYPE` maps each
supported data type to the record class that reads it.
Arguments come from the caller (for example the train command after reading
the training configuration); `PreparedDataset` does not read the
configuration itself.

`write(run_directory)` writes `train.jsonl` and `validation.jsonl` (UTF-8, LF,
`meta` included, exactly the content `split_revision` was computed from) and
then `split.json` into the run's `train/` directory, so `split.json` exists
only when both data files are complete. If any of the three files exists,
`FileExistsError` is raised before anything is written. Reading a prepared
dataset back from a run is not implemented until a step needs it.

## Manifests

Each manifest is one frozen, keyword-only dataclass per JSON description
file, kept with the step that writes it or in `shared/` when several steps
read it. Each manifest records the hash of its upstream, so any exported model can
be traced back to its data:

```text
DatasetManifest ◄── SplitManifest ◄── ModelManifest ◄── ExportManifest
 data_revision       split_revision    model_id
```

| Module | Class | Describes | Written by |
| --- | --- | --- | --- |
| `shared/manifest/manifest_base.py` | `ManifestBase` | Shared `to_dict`, `from_dict`, `write(str_file_path)`, `read(str_file_path)` | — |
| `shared/dataset/dataset_manifest.py` | `DatasetManifest` | One dataset JSON Lines file | `write_dataset` |
| `training/split_manifest.py` | `SplitManifest` | The train/validation split of one training run | `PreparedDataset.from_dataset` |
| `shared/manifest/model_manifest.py` | `ModelManifest` | A trained LoRA adapter, its base model revision, data, split, settings and environment | Pending (training) |
| `export/export_manifest.py` | `ExportManifest` | A merged GGUF file, its adapter, llama.cpp commit and quantization | Pending (export) |

Every manifest has `format_version` first and `create_at` (UTC `datetime`)
last. `ManifestBase` stores `datetime` fields as ISO 8601 text and Enum fields
as their values; unknown keys fail in the constructor. `write` never
overwrites an existing file; it raises `FileExistsError`.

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

`shared/config/` is pure Python and reads two TOML files with the standard library
`tomllib`. Every field is required and unknown keys are rejected, so a file
always shows the complete experiment.

| Module | Class or function | Describes |
| --- | --- | --- |
| `training_config.py` | `TrainingConfig` | One experiment: `model`, `data`, `trainer`; `compute_hash()` gives `ModelManifest.config_hash` |
| `model_config.py` | `ModelConfig` | Base model identity and revision, quantization, compute dtype, LoRA settings |
| `data_config.py` | `DataConfig` | `split_seed`, `validation_ratio`, `mix_ratio` (passed to `PreparedDataset.from_dataset`), `max_length` and `chat_template_options` |
| `trainer_config.py` | `TrainerConfig` | Training seed, learning rate and schedule, epochs, batch size, gradient accumulation, warmup, gradient checkpointing, evaluation and save schedule |
| `machine_config.py` | `MachineConfig` | This machine's `models_directory`, `datasets_directory`, `runs_directory`; `get_base_model_directory(str_base_model)` |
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
# Qwen3.5 text linear layers: full attention, linear attention, MLP
lora_target_modules = [
    "q_proj", "k_proj", "v_proj", "o_proj",
    "in_proj_qkv", "in_proj_z", "in_proj_a", "in_proj_b", "out_proj",
    "gate_proj", "up_proj", "down_proj",
]

[data]
split_seed = 42
validation_ratio = 0.34
mix_ratio = { counter = 0.5 }        # may be {}
max_length = 512                     # tokens; the trainer truncates
chat_template_options = { enable_thinking = false }  # template variables; may be {}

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
sections. Base models are shared by every project and only read, while
datasets and runs belong to one project:

```toml
models_directory = 'D:\HuggingFace\Models'
datasets_directory = '<data root>\ILeague\datasets'
runs_directory = '<data root>\ILeague\runs'
```

`MachineConfig.get_base_model_directory()` joins `models_directory` with the
last segment of `base_model`, keeping its case (`Qwen3.5-2B`), while the run
ID uses it in lowercase. `TrainingConfig.compute_hash()` is the SHA-256 of canonical JSON
(sorted keys, Enum values, a hash format version) without machine paths and
without fields marked as observation only (`logging_steps`,
`save_total_limit`), so the same experiment gives the same hash on every
machine. Changing batch size or gradient accumulation changes the hash.
Validation raises the `framework_common.errors.standalones.validation` errors.
`shared/model/function_base_model.py` holds `verify_base_model_revision(str_directory,
str_expected_revision)`. `hf download --revision <commit> --local-dir <directory>`
writes one `.metadata` file per downloaded file under
`.cache/huggingface/download/`, and its first line is the source commit. The
check passes only when every file records `base_model_revision`; a copy
without these files raises `FileNotFoundError` with the download command, and
other or mixed commits raise `BaseModelRevisionMismatchError`.
`verify_chat_template_options(str_directory, dic_options)` checks that every
`chat_template_options` name appears as a whole word in the base model's
`chat_template.jinja`, because `apply_chat_template` silently ignores
variables its template never reads; a missing name raises
`ValueValidationError`. The names belong to the template, not the Framework,
so they are plain strings rather than an Enum. Qwen3.5 4B and 9B think by
default and need `enable_thinking = false` for data without reasoning.
`verify_lora_target_modules(str_directory, tpl_enm_modules)` reads the
architecture from `config.json` without loading weights; an unknown
architecture or a module it does not contain raises
`ValueValidationNotAllowedError` with the allowed values.
The quantization, compute dtype, learning rate scheduler, model architecture
and LoRA target module Enums live in `framework_common.enums.training`.
`EnumTrainingModelArchitecture` values are the `model_type` of a base model's
`config.json` (`qwen3`, `qwen3_5`). Each `EnumTrainingLoraTargetModule` member
carries the architectures that contain it, like `EnumCurrency` carries its
currency type: the 12 text linear layers of Qwen3.5, seven of which Qwen3
shares. Members exist only for architectures actually trained; a new
architecture marks the names it shares and adds only the missing ones.

## Run directories

`shared/run/run_directory.py` holds `RunDirectory`, which names every file of one
training run. A run lives at `<runs_directory>/<run_id>`:

```text
<time>-<base model>-<project>-<scope>-<input hash>
20261220-2130-qwen3.5-2b-ileague-bp-recommend-a0957350
```

| Part | Source |
| --- | --- |
| Time | Local time, `YYYYMMDD-HHmm` |
| Base model | Last segment of `ModelConfig.base_model`, lowercase |
| Project | Supplied by the consumer, such as `ileague` |
| Scope | The dataset name, named by purpose such as `bp-recommend`; its contents are tracked by `kind_counts` and `data_revision` |
| Input hash | First 8 characters of `RunDirectory.compute_input_hash(config_hash, data_revision)`, so it changes when either the settings or the data change |

Project and scope take 1 to 40 lowercase letters, digits and hyphens; the
base model part also allows dots. The run ID is also the `model_id` of the
adapter the run trains.

`RunDirectory.create(...)` creates the run directory and raises
`FileExistsError` when it already exists; `RunDirectory.open(...)` opens an
existing run. Each step writes into its own subdirectory, and file names are
added when the code that writes them is implemented:

```text
<run_id>/
└── train/
    ├── config.toml        copy of the training TOML file
    ├── split.json         SplitManifest
    ├── train.jsonl
    └── validation.jsonl
```

`evaluations/` and `exports/` follow when evaluation and export are
implemented. The class only builds paths and creates the run directory; each
file's owner writes its content and creates subdirectories as needed. Base
model files are only read, never written.

## Commands

Each step folder holds its command module. Each `run_<name>_command()` parses its
arguments (defaulting to the process arguments), returns a process exit code,
and leaves logging configuration to the consuming entry point. Consumers write
a thin entry function that configures logging, supplies project-specific
parts, and calls the Framework command; the Framework declares no
`[project.scripts]` of its own.

| Module | Function | Arguments | Status |
| --- | --- | --- | --- |
| `synthesis/synthesize_command.py` | `run_synthesize_command(fnc_create_synthesizers, dic_extra=None)` | `--out` | Implemented: runs the supplied synthesizers, writes the dataset with the synthesizer names as source and `dic_extra` in the manifest, prints a summary |
| `training/train_command.py` | `run_train_command(str_project)` | `--config`, `--machine`, `--dataset` | Run preparation implemented; training pending, so it returns 1 after preparing |
| `evaluation/evaluate_command.py` | `run_evaluate_command()` | `--run` | Placeholder |
| `export/export_command.py` | `run_export_command()` | `--run` | Placeholder |

`fnc_create_synthesizers` is a callback supplied by the consumer; it builds the
synthesizers and their services, so the Framework never knows about project
databases.

`run_train_command` takes the project part of the run ID, such as `ileague`,
from the consumer. `--config` is `training.toml`, `--machine` is `local.toml`,
and `--dataset` names a directory under `datasets_directory` that also becomes
the run scope. The command:

1. Checks the dataset name with the run scope rules, then reads both
   configuration files.
2. Checks that the base model directory exists, that its download metadata
   records `base_model_revision`, that its chat template uses every
   `chat_template_options` name, and that its architecture contains every
   `lora_target_modules` name.
3. Reads the dataset manifest, picks the record class for its data type,
   reads and verifies the dataset, then splits it with `[data]` settings.
4. Creates the run directory with `TrainingConfig.compute_hash()` and the
   dataset's `data_revision`.
5. Copies `training.toml` byte for byte to `train/config.toml` and writes the
   prepared dataset.

Any failure in steps 1 to 3 leaves no run directory. A failure after step 4
keeps the run directory and logs its path. Loading the base model and
training follow with the `actual-training` extra.

The train, evaluate and export modules must not import the
`actual-training` extra at module level when they are implemented.

## Current scope

Training, evaluation, and export implementations are pending design and will
be added step by step.
