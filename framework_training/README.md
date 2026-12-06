# Framework Training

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

`dataset/` holds one frozen dataclass per TRL dataset type. Each record is one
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
are removed before data reaches the trainer. Records convert with `to_dict`,
`to_json_line`, `from_dict` and `from_json_line`; missing fields fail in the
constructor. Content validation is not implemented yet.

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

## Dataset writing

`dataset/function_dataset.py` provides `write_dataset(str_directory,
lst_records)`. It writes `dataset.jsonl` (UTF-8, one record per line, LF) and
`manifest.json`, then returns the manifest. The manifest holds
`format_version`, `data_revision` (SHA-256 of the JSON Lines content, so the
same records in the same order give the same revision), `created_at` (UTC), and
the record count plus counts per data type, kind and group. An existing
`dataset.jsonl` is never overwritten; `FileExistsError` is raised instead.

## Commands

`cli/` holds one module per command. Each `run_<name>_command()` parses its
arguments (defaulting to the process arguments), returns a process exit code,
and leaves logging configuration to the consuming entry point. Consumers write
a thin entry function that configures logging, supplies project-specific
parts, and calls the Framework command; the Framework declares no
`[project.scripts]` of its own.

| Module | Function | Arguments | Status |
| --- | --- | --- | --- |
| `synthesize_command.py` | `run_synthesize_command(fnc_create_synthesizers)` | `--out` | Implemented: runs the supplied synthesizers, writes the dataset, prints a summary |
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
