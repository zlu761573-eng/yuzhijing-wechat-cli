"""Decrypt local database copies with existing cached keys only. Never reads process memory."""

import json
import os
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from . import crypto
from .privacy import redact_text


WX_CONTAINER_MACOS = Path.home() / "Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files"


def find_wechat_main_pid():
    from .safety import blocked
    blocked()



def find_wechat_pids():
    from .safety import blocked
    blocked()



def find_db_storage() -> Optional[Path]:
    """定位当前账号的 db_storage 目录（xwechat_files/<wxid>_<r>/db_storage/）。"""
    sys_name = platform.system()
    if sys_name == "Darwin":
        if not WX_CONTAINER_MACOS.exists():
            return None
        candidates = []
        for child in WX_CONTAINER_MACOS.iterdir():
            if child.is_dir() and not child.name.startswith("all_users"):
                ds = child / "db_storage"
                if ds.is_dir():
                    mt = max((f.stat().st_mtime for f in ds.rglob("*.db")), default=0)
                    candidates.append((mt, ds, child.name))
        if not candidates:
            return None
        candidates.sort(reverse=True)
        return candidates[0][1]
    if sys_name == "Windows":
        from . import find_keys_windows
        return find_keys_windows.find_db_storage_windows()
    return None


def enumerate_dbs(db_storage: Path) -> List[Path]:
    """列所有 .db 文件，跳过 -shm / -wal。"""
    return sorted([p for p in db_storage.rglob("*.db")])


def run_key_scanner(scanner_binary, pid):
    from .safety import blocked
    blocked()



def match_keys_to_dbs(candidates: List[str], dbs: List[Path],
                      verbose: bool = True) -> Dict[str, str]:
    """对每个 db 试候选 key，返回 {db_path: key_hex}。

    优化：先用第一个 db 把所有 working keys 找出来（candidates 集合 → working_keys 子集），
    再用 working_keys 去覆盖其他 db。这样从 O(N_cand × N_db) 降到 O(N_cand + N_working × N_db)。
    """
    if not dbs or not candidates:
        return {}

    if verbose:
        print(f"▶ 阶段 A: 用首个 db ({dbs[0].name}) 锁定 working key 集合…", file=sys.stderr)

    # 阶段 A：找首个 db 能用的所有 key
    working: List[str] = []
    for i, k in enumerate(candidates):
        if crypto.quick_verify_key(dbs[0], k):
            working.append(k)
        if verbose and (i + 1) % 500 == 0:
            print(f"  ... {i+1}/{len(candidates)}", file=sys.stderr)
    if verbose:
        print(f"  ✓ 首个 db 锁定 {len(working)} 个 working key", file=sys.stderr)

    if not working:
        # 首个 db 没匹配，挨个试（fallback —— 不太可能发生）
        if verbose:
            print(f"  首个 db 没匹配，全量回退…", file=sys.stderr)
        found: Dict[str, str] = {}
        for db in dbs:
            for k in candidates:
                if crypto.quick_verify_key(db, k):
                    found[str(db)] = k
                    break
        return found

    # 阶段 B：用 working key 集合覆盖其他 db
    if verbose:
        print(f"▶ 阶段 B: 用 {len(working)} 个 working key 覆盖剩余 {len(dbs)-1} 个 db…",
              file=sys.stderr)
    found: Dict[str, str] = {str(dbs[0]): working[0]}
    for db in dbs[1:]:
        for k in working:
            if crypto.quick_verify_key(db, k):
                found[str(db)] = k
                break
    return found


def decrypt_all(db_storage: Path, key_map: Dict[str, str], out_root: Path) -> Dict[str, dict]:
    """按 key 解所有 db，输出到 out_root/<rel>。"""
    results = {}
    out_root.mkdir(parents=True, exist_ok=True)
    for enc_path_str, key_hex in key_map.items():
        enc_path = Path(enc_path_str)
        rel = enc_path.relative_to(db_storage)
        out_path = out_root / rel
        try:
            info = crypto.decrypt_db(enc_path, out_path, key_hex)
            results[str(rel)] = {"ok": True, **info}
        except Exception as e:
            results[str(rel)] = {"ok": False, "err": redact_text(str(e)), "error_type": type(e).__name__}
    return results


def full_pipeline(scanner: Path, data_dir: Path,
                  cached_keys: Optional[Path] = None,
                  output_root: Optional[Path] = None,
                  cached_only: bool = True) -> dict:
    """Read cache only. Legacy scanner/cached_only arguments cannot enable scanning."""
    storage = find_db_storage()
    if not storage:
        raise RuntimeError(
            "找不到微信数据目录。请先登录微信桌面版至少一次。\n"
            f"  macOS:   {WX_CONTAINER_MACOS}\n"
            f"  Windows: %USERPROFILE%\\Documents\\WeChat Files\\<wxid>\\db_storage"
        )
    dbs = enumerate_dbs(storage)
    if output_root is not None:
        from .snapshot import source_fingerprint, MAX_FILES
        if len(dbs) > MAX_FILES:
            raise RuntimeError('snapshot source database bound exceeded')
        source_fingerprints = {str(db.relative_to(storage)): source_fingerprint(db) for db in dbs}
    else:
        source_fingerprints = None
    print(f"▶ 找到 {len(dbs)} 个加密 db @ {storage.parent.name}", file=sys.stderr)

    # Fail closed on unavailable/malformed caches, without overwriting any key file.
    import re
    if cached_keys is None or not cached_keys.is_file() or cached_keys.is_symlink():
        raise RuntimeError('有效密钥缓存不可用；未扫描进程、未修改微信。')
    try:
        cached = json.loads(cached_keys.read_text())
        if not isinstance(cached, dict):
            raise ValueError()
    except (OSError, ValueError):
        raise RuntimeError('密钥缓存无法读取或格式无效；未修改缓存。') from None
    key_map = {}
    for db in dbs:
        rel = str(db.relative_to(storage))
        key = cached.get(rel) or cached.get(rel.replace("\\", "/"))
        if isinstance(key, str) and re.fullmatch(r'[0-9a-fA-F]{64}', key):
            try:
                valid = crypto.quick_verify_key(db, key)
            except (OSError, ValueError):
                valid = False
            if valid:
                key_map[str(db)] = key
    matched = len(key_map)
    if not matched:
        raise RuntimeError('缓存密钥未覆盖任何数据库；已停止，不获取新密钥。')
    print(f"▶ 仅缓存密钥匹配 {matched}/{len(dbs)} 个库", file=sys.stderr)

    # 解密所有
    actual_output = output_root if output_root is not None else data_dir / 'decrypted'
    print(f"▶ 解密 → {actual_output}", file=sys.stderr)
    results = decrypt_all(storage, key_map, actual_output)
    if source_fingerprints is not None:
        for rel, result in results.items():
            captured = result.get('stable_capture')
            if result.get('ok') is True and isinstance(captured, dict):
                source_fingerprints[rel] = captured['source']
    ok = sum(1 for v in results.values() if v.get("ok"))
    fail = matched - ok

    return {
        "data_dir": str(data_dir),
        "db_storage": str(storage),
        "dbs_total": len(dbs),
        "dbs_matched": matched,
        "dbs_decrypted_ok": ok,
        "dbs_failed": fail,
        "missing_keys": [str(Path(d).relative_to(storage)) for d in dbs if str(d) not in key_map],
        "results": results,
        "source_fingerprints": source_fingerprints,
    }
