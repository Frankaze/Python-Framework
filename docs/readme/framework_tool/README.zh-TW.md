# Framework Tool

[English](../../../framework_tool/README.md) · 繁體中文

集中管理 Framework、ILeague 與 IndicatorBlitz 的 Python 工具。這是用 `uv init --bare --pin-python --python 3.13` 建立的 uv 專案，包含版本設定、共用規則與檢查腳本。

| 檔案 | 用途 |
| --- | --- |
| `pyproject.toml`、`uv.lock` | 鎖定工具版本，`dev` 群組目前使用 `ruff==0.17.6` |
| `ruff.toml` | 共用 Ruff 規則，`target-version = "py313"` |
| `scripts/scpt_check_python.ps1` | Windows 檢查腳本 |
| `scripts/scpt_check_python.sh` | macOS 檢查腳本（zsh，尚待 macOS 實機驗證） |

Framework 套件和產品共用此處以 `==` 鎖定的 Ruff。升級時在本目錄執行 `uv add --dev "ruff==<version>"`，再檢查 Framework 與所有產品的 `src`。Ruff 0.x 的次版本可能調整預設規則及格式，相關修正應和升級一起處理。

## VS Code

Ruff 擴充套件自帶的 Ruff 會隨擴充更新。可在使用者設定指定這個 uv 專案的 Ruff，讓編輯器和腳本使用同一版本。路徑依電腦而異，先執行 `uv sync` 建立 `.venv`。

```jsonc
// Windows
"ruff.path": ["D:\\Git\\python-framework\\framework_tool\\.venv\\Scripts\\ruff.exe"]
// macOS
"ruff.path": ["/Users/<user>/<path>/python-framework/framework_tool/.venv/bin/ruff"]
```

## Ruff 規則

Ruff 從被檢查檔案的目錄向上查找設定。各儲存庫以自己的 `ruff.toml` 繼承共用設定並補充第一方套件名，供匯入排序使用。

```toml
extend = "<relative path>/framework_tool/ruff.toml"

[lint.isort]
known-first-party = ["<repository packages>", "framework_common"]
```

[Framework 根目錄的 Ruff 設定](../../../ruff.toml)也採用此方式。跨專案規則放在本工具專案，各儲存庫只保留自己的設定。

## 檢查程式碼

腳本用 `uv run --project` 執行本專案所鎖定的 Ruff。uv 初次執行時會建立本專案的 `.venv`。

在與 `python-framework` 同層的產品根目錄執行 Windows 指令：

```powershell
..\python-framework\framework_tool\scripts\scpt_check_python.ps1
..\python-framework\framework_tool\scripts\scpt_check_python.ps1 -Path src\ileague_api
..\python-framework\framework_tool\scripts\scpt_check_python.ps1 -Fix
```

macOS 指令：

```zsh
../python-framework/framework_tool/scripts/scpt_check_python.sh
../python-framework/framework_tool/scripts/scpt_check_python.sh src/ileague_api
../python-framework/framework_tool/scripts/scpt_check_python.sh --fix
```

| 模式 | 執行步驟 | 修改檔案 |
| --- | --- | --- |
| 預設 | `ruff check`、`ruff format --check` | 否 |
| `-Fix` / `--fix` | `ruff check --fix`、`ruff format` | 是 |

預設檢查目前目錄。即使前一步失敗，各步驟都會執行。任何步驟失敗會以狀態碼 1 結束。Ruff 會略過 `.venv` 與 Git 忽略的檔案。

也可以直接呼叫 Ruff：

```powershell
uv run --project ..\python-framework\framework_tool ruff check src
```
