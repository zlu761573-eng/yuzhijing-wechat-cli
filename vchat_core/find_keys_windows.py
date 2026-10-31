"""Windows local path discovery only; no process handles or memory reads."""
import platform
from pathlib import Path
from typing import Optional
from .safety import blocked

def _is_windows():
    return platform.system() == 'Windows'

def find_db_storage_windows() -> Optional[Path]:
    """Windows 上微信数据通常在 %USERPROFILE%/Documents/WeChat Files/<wxid>/db_storage/"""
    if not _is_windows():
        return None
    candidates = [
        Path.home() / "Documents" / "WeChat Files",
        Path.home() / "Documents" / "xwechat_files",
    ]
    for base in candidates:
        if base.exists():
            for child in base.iterdir():
                if child.is_dir() and child.name not in ("All Users", "Applet"):
                    ds = child / "db_storage"
                    if ds.is_dir():
                        return ds
    return None

find_keys = blocked
find_wechat_pid = blocked
_open_process = blocked
_read_region = blocked
