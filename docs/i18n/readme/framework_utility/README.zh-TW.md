# Framework Utility

[English](../../../../framework_utility/README.md) · 繁體中文

提供 Python 3.13 以上應用程式共用的執行期工具。`framework-utility` 以可編輯的同層路徑引用 `framework-common`，並鎖定 `pwdlib[argon2]==0.4.2`、`pillow==13.0.0`、`pi-heif==1.4.0`。在套件目錄執行 `uv sync --locked` 建立本機環境。

若應用程式位於同層儲存庫的 `src/<package>/`，在該應用套件目錄執行：

```powershell
uv add --editable ../../../python-framework/framework_utility
```

Framework 內的同層套件使用 `uv add --editable ../framework_utility`。匯入 Utility 的套件應直接宣告依賴。

## 結構

依功能分目錄，`function_` 模組放函式，`_mixin` 模組放 mixin，其餘模組各提供一個可注入的類別。

```text
framework_utility/
├── image/
│   └── image_converter.py    ImageConverter
├── log/
│   ├── logger_mixin.py       LoggerMixin
│   └── function_logging.py   configure()
├── password/
│   └── password_hasher.py    PasswordHasher
└── token/
    └── token_generator.py    TokenGenerator
```

```python
from framework_utility.image.image_converter import ImageConverter
from framework_utility.log import function_logging
from framework_utility.log.logger_mixin import LoggerMixin
from framework_utility.password.password_hasher import PasswordHasher
from framework_utility.token.token_generator import TokenGenerator
```

直接從定義模組匯入。依賴 `self` 的行為可用 mixin，例如根據實際類別取得 logger。有設定、建立成本或測試替換需求時用可注入的物件。無狀態且不需要設定的計算使用函式。

## 日誌

- `LoggerMixin` 提供依實際子類別模組（`type(self).__module__`）命名的 `_logger`。Framework 的 Controller、Model、MCP tool、Repository、Session manager、Service 和 Source 基底都繼承它。
- `function_logging.configure(enm_log_level, *, tpl_str_logger_prefixes)` 在啟動時設定整個程序，輸出至 stdout，使用 UTC 時戳。應用程式所列前綴與 `framework_` 採指定層級，其餘 logger 保留 WARNING 以上。請在組裝入口建立物件前呼叫。

## 圖片

`ImageConverter(int_size=256, int_quality=85)` 使用 Pillow 讀取上傳圖片。匯入模組會註冊僅支援解碼的 pi-heif，可開啟 Apple 裝置的 HEIC／HEIF 照片。原生函式庫採寬鬆授權，大小與品質可依實例設定。

- `read_info(byt_image)` 完整解碼後回傳 Pillow 格式與依 EXIF 方向校正後的寬高。格式常數包括 `STR_FORMAT_JPEG`、`STR_FORMAT_PNG`、`STR_FORMAT_HEIF`。
- `to_square_jpeg(byt_image)` 校正方向、置中裁成正方形，以 Lanczos 調整大小，將透明區域填白，輸出 JPEG。保留色彩描述檔，移除 GPS 等 EXIF 資料。

無法解碼時會拋出 `PIL.UnidentifiedImageError`，像素超出 Pillow 安全限制時拋出 `PIL.Image.DecompressionBombError`。上傳允許的格式和檔案大小由應用程式決定。

## 密碼

`PasswordHasher(pwdh_hash=None)` 以 pwdlib 建議的 Argon2id 設定提供 `hash()`、`verify()` 和 `verify_and_update()`。舊雜湊若採用舊參數，後者也回傳新雜湊。參數記錄於每筆雜湊中，可持續驗證既有值。測試可傳入成本較低的 `PasswordHash`。

```python
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

psh_password: PasswordHasher = PasswordHasher(
    PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8, parallelism=1),))
)
```

預設每次雜湊約使用 64 MiB。應依主機記憶體規劃登入並行量。

## Token

`TokenGenerator(str_prefix="", int_byte_count=32)` 產生不帶內容的 Bearer token。`generate()` 回傳前綴及 `secrets` 產生的 URL 安全值，`hash()` 回傳 64 字元 SHA-256 十六進位摘要。Token 僅顯示一次，資料庫只存雜湊。可用 `ilgs_`（工作階段）、`ilgk_`（API key）等前綴方便辨識發行系統與憑證種類。高熵的隨機 token 可用 SHA-256，密碼仍使用 Argon2。

在應用程式組裝入口建立一個 `PasswordHasher`、每種 token 一個 `TokenGenerator`、每種圖片設定一個 `ImageConverter`，如同 `DatabaseSessionManager` 一樣注入。
