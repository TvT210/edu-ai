"""后端应用包。

把 app/packages 加入 sys.path，使智能体 SDK 可以用 `edagent.*` 导入
（与 backend/AGENT.md 的约定一致），避免 `app.packages.edagent` 双份实例。
"""

import sys
from pathlib import Path

_PACKAGES_DIR = Path(__file__).resolve().parent / "packages"
if str(_PACKAGES_DIR) not in sys.path:
    sys.path.insert(0, str(_PACKAGES_DIR))
