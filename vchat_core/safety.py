"""No bypass switch: this distribution only consumes existing local key caches."""
MESSAGE = "本版本仅使用已有缓存密钥；setup/key/image-key、重签名、进程扫描、注入与自动重启均已禁用。缺少密钥时停止或报告未覆盖，不自动恢复。"
def blocked(*args, **kwargs):
    raise RuntimeError(MESSAGE)
