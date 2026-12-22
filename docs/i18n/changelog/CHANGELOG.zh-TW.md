# 版本歷程

[English](../../../CHANGELOG.md) · 繁體中文

本文件記錄本方案的所有重要變更。

格式參考 [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)，版本號採用語意化版本控制（`0.0.0` 為初始基線、`0.0.x` 為修補、`0.x.0` 為向下相容的新增項目、`1.0.0+` 為正式版本）。

預計初始發布 tag：`prod-pfk-core-v0.0.0`（`v0.0.0`，尚未發布）。

## [尚未發布]

### 新增

- 共用應用程式基礎套件：`framework_common`、`framework_repository`、`framework_service`、`framework_source`、`framework_fastapi`、`framework_job`、`framework_training` 與 `framework_utility`。
- 共用開發工具專案（`framework_tool`，集中鎖定 Ruff 規則與檢查腳本）與 pytest 測試底座（`framework_test`）。
- 置於 `docs/i18n/` 的雙語文件結構、雙語版本歷程與 MIT `LICENSE`。
