"""校验 docs/sql/*.sql 与 ORM 模型是否漂移（列名级别）。

用法：
    python tools/verify_ddl.py

背景：DDL 是 A 冻结的共享产物，ORM 由各域自己写。开发用 SQLite（ORM create_all 建表），
部署走 PostgreSQL（按 DDL 建表），两者不一致时生产会静默缺列/多列。
本脚本只比对表名与列名，不比对类型（类型差异由迁移评审把关）。
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SQL_DIR = ROOT / "docs" / "sql"

TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s*\((.*?)\)\s*;", re.S | re.I
)
SKIP_PREFIX = ("primary", "foreign", "unique", "constraint", "check", "exclude")


def parse_ddl(path: Path) -> dict[str, set[str]]:
    """从一份 .sql 里解析出 {表名: {列名}}。"""

    tables: dict[str, set[str]] = {}
    text = path.read_text(encoding="utf-8")
    for name, body in TABLE_RE.findall(text):
        cols: set[str] = set()
        for raw in body.splitlines():
            line = raw.split("--", 1)[0].strip().rstrip(",")
            if not line:
                continue
            head = line.split()[0].lower()
            if head in SKIP_PREFIX:
                continue
            cols.add(line.split()[0].strip('"').lower())
        tables[name.lower()] = cols
    return tables


def load_ddl() -> dict[str, set[str]]:
    merged: dict[str, set[str]] = {}
    for path in sorted(SQL_DIR.glob("*.sql")):
        for name, cols in parse_ddl(path).items():
            if name in merged:
                print(f"[重复] 表 {name} 在多份 DDL 中出现，以最后一次为准：{path.name}")
            merged[name] = cols
    return merged


def load_orm() -> dict[str, set[str]]:
    tmp = Path(tempfile.mkdtemp(prefix="edu-ai-ddl-"))
    cfg = tmp / "config.yaml"
    cfg.write_text(
        f"db_url: sqlite+aiosqlite:///{(tmp / 'verify.db').as_posix()}\n", encoding="utf-8"
    )
    os.environ["EDU_AI_CONFIG"] = str(cfg)

    sys.path.insert(0, str(BACKEND))
    sys.path.insert(0, str(BACKEND / "app" / "packages"))

    import app.modules  # noqa: F401  确保各域模型注册到 Base.metadata
    from app.core.db import Base

    return {
        name.lower(): {col.name.lower() for col in table.columns}
        for name, table in Base.metadata.tables.items()
    }


def main() -> int:
    ddl = load_ddl()
    orm = load_orm()

    problems: list[str] = []
    for name in sorted(set(ddl) - set(orm)):
        problems.append(f"DDL 有表 {name}，ORM 没有对应模型")
    for name in sorted(set(orm) - set(ddl)):
        problems.append(f"ORM 有表 {name}，DDL 缺少建表语句")
    for name in sorted(set(ddl) & set(orm)):
        missing = sorted(ddl[name] - orm[name])
        extra = sorted(orm[name] - ddl[name])
        if missing:
            problems.append(f"{name}: DDL 有而 ORM 缺列 {missing}")
        if extra:
            problems.append(f"{name}: ORM 有而 DDL 缺列 {extra}")

    for name in sorted(set(ddl) | set(orm)):
        print(f"{name}: DDL {len(ddl.get(name, ()))} 列 / ORM {len(orm.get(name, ()))} 列")

    if problems:
        print("\n发现漂移：")
        for item in problems:
            print(f"  - {item}")
        return 1

    print("\nDDL 与 ORM 一致（表名 + 列名）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
