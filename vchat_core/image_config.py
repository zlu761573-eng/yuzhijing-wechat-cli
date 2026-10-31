"""Load existing account-bound image config; key extraction is disabled."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from . import image_codec


def source_identity(storage):
    return 'wechat-local-source:' + hashlib.sha256(str(storage.resolve()).encode()).hexdigest()


def load_config(data_dir, storage):
    path = Path(data_dir)/'config.json'
    if path.is_symlink():
        raise RuntimeError('image config cannot be a symlink')
    config = json.loads(path.read_text()) if path.exists() else {}
    bound = config.get('_image_source_identity')
    if bound and bound != source_identity(storage):
        raise RuntimeError('image config belongs to a different local account')
    return config


def find_sample(storage):
    attach = storage.parent/'msg/attach'
    # Only the selected account; never fall through to another account.
    if not attach.is_dir():
        raise RuntimeError('selected account has no image cache')
    for path in sorted(attach.glob('*/????-??/Img/*.dat'), key=lambda p:p.stat().st_mtime, reverse=True):
        if path.is_symlink():
            continue
        with path.open('rb') as stream:
            if stream.read(6) == image_codec.V2_MAGIC_6:
                return path
    raise RuntimeError('selected account has no cached V2 image sample')


def repair(*args, **kwargs):
    from .safety import blocked
    blocked()

