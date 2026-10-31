"""Credential filtering at output boundaries; never use it to rewrite key caches.

Preserves business text and record IDs. This is credential redaction, not PII
anonymization. Undecodable raw message blobs are omitted from exports.
"""
import functools
import html
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

MASK = '[REDACTED]'
_NAMES = r'(?:[\w:.-]*(?:aes[_-]?key|token|ticket|password|passwd|secret|cookie|authorization)[\w:.-]*|(?:api|private|encryption|encrypt|decryption|decrypt|access|session|auth|db|raw|image)[_-]?key(?:[_-]?hex)?|key(?:[_-]?hex)?|skey|wxsid|passphrase|auth|raw_content_base64|cdn[\w.-]*url)'
_FIELD = re.compile(r'(?i)^' + _NAMES + r'$')
_ATTR = re.compile(r'(?is)(?<![\w.-])(' + _NAMES + r')(\s*[=:]\s*)(["\'])(.*?)\3')
_TAG = re.compile(r'(?is)(<(' + _NAMES + r')\b[^>]*>).*?(</\2\s*>)')
_BARE = re.compile(r'(?i)(?<![\w.-])(' + _NAMES + r')(\s*[=:]\s*)(?!["\'\[])[^\s,;<>}&]+')
_URL = re.compile(r'https?://[^\s<>"\']+', re.I)
_BEARER = re.compile(r'(?i)\b(Bearer|Basic)\s+[A-Za-z0-9+/=_~.\-]+')

def _url(match):
    try:
        value = urlsplit(match.group())
        # Query/fragment may carry temporary credentials under arbitrary names.
        netloc = value.netloc.rsplit('@', 1)[-1]
        return urlunsplit((value.scheme, netloc, value.path, '', ''))
    except ValueError:
        return '[REDACTED URL]'

def redact_text(value, _depth=0):
    if _depth > 12:
        return MASK
    text = str(value)
    if not text:
        return text
    # Decode embedded JSON rather than redacting serialized chunks; JSON stays valid.
    if text.lstrip().startswith(('{', '[')):
        try:
            parsed = json.loads(text)
        except (ValueError, RecursionError):
            pass
        else:
            if isinstance(parsed, (dict, list)):
                return json.dumps(redact(parsed, _depth + 1), ensure_ascii=False)
    for _ in range(4):
        decoded = html.unescape(text)
        if '\\"' in decoded:
            decoded = decoded.replace('\\"', '"')
        # Encoded structured payloads can contain hidden credential names.
        if re.search(r'%(?:22|3c|3d)', decoded, re.I):
            decoded = unquote(decoded)
        if decoded == text:
            break
        text = decoded
    else:
        if html.unescape(text) != text or re.search(r'%(?:22|3c|3d)', text, re.I):
            return MASK
    text = _BEARER.sub(lambda m: m[1] + ' ' + MASK, text)
    text = re.sub(r'(?im)\b(authorization|proxy-authorization|cookie|set-cookie)(\s*:\s*)[^\r\n]+',
                  lambda m: m[1] + m[2] + MASK, text)
    text = re.sub(r"(?is)([\"'])(" + _NAMES + r")\1(\s*:\s*)([\"'])(.*?)\4",
                  lambda m: m[1] + m[2] + m[1] + m[3] + m[4] + MASK + m[4], text)
    text = _TAG.sub(lambda m: m[1] + MASK + m[3], text)
    text = _ATTR.sub(lambda m: m[1] + m[2] + m[3] + MASK + m[3], text)
    # Handles cut-off XML/JSON in older summary commands (no closing quote).
    text = re.sub(r'(?is)(?<![\w.-])(' + _NAMES + r')(\s*[=:]\s*)(["\'])([^"\'\n]*)(?=$|\n)',
                  lambda m: m[1] + m[2] + m[3] + MASK, text)
    text = _BARE.sub(lambda m: m[1] + m[2] + MASK, text)
    text = _BEARER.sub(lambda m: m[1] + ' ' + MASK, text)
    return _URL.sub(_url, text)

def redact(value, _depth=0):
    if _depth > 12:
        return MASK
    if isinstance(value, dict):
        return {str(k): MASK if _FIELD.fullmatch(str(k)) else redact(v, _depth + 1)
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v, _depth + 1) for v in value]
    if isinstance(value, str):
        return redact_text(value, _depth + 1)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return '[BINARY OMITTED]'
    return value

def public_result(function):
    @functools.wraps(function)
    def wrapped(*args, **kwargs):
        return redact(function(*args, **kwargs))
    return wrapped

def write_private_text(path, text, encoding='utf-8'):
    """Atomic sanitized export, mode 0600; never follows a destination symlink."""
    path = Path(path)
    if path.is_symlink():
        raise RuntimeError('export destination cannot be a symlink')
    fd, tmp = tempfile.mkstemp(prefix='.vchat-export-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding=encoding) as stream:
            stream.write(redact_text(text))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)
