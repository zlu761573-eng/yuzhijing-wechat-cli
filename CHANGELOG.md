# 变更记录

## 2.1.0+yuzhijing.cached · 安装修复 — 2026-12-09

- 修复按 README 安装总是失败：旧说明要求 `python3 -m pip install` 到系统 Python，Homebrew／新版 Linux Python 按 PEP 668 拒绝（`externally-managed-environment`）；`install.sh` 改为在 `~/.local/share/vchat/venv` 建虚拟环境并装 `cryptography`、`zstandard`。
- `~/.local/bin/vchat` 从软链改为固定使用该虚拟环境的启动器；`~/.local/bin` 不在 PATH 时写入 shell 配置（`VCHAT_NO_PATH_EDIT=1` 跳过），README 验证步骤改用完整路径，避免当前终端 `command not found`。
- 修复 macOS 自带 bash 3.2 下 `$RC）` 被当作变量名一部分导致输出乱码。
- 增加 Python 3.9+ 检查、依赖安装失败提示、常见问题表、更新与卸载说明。版本号与功能不变。

## 2.1.0+yuzhijing.cached — 2026-11-30

基线：予之境 `7ab88531c1dd5c07dff6704a12a17452905be367`。对比上游公开同步提交 `08bfad2ee3645b28e11412ce5daa830c3ec2947b`（2026-11-11，vchat 树 `db6cfa0c3c7ff7efdb048a9922661afabe94feeb`）。

- 移植 `corpus stats/export --conversation`：只扫描指定精确会话 ID 的消息表；时间窗、会话及快照共同绑定续传游标；恢复时丢失或更换会话参数提前报错。
- 移植 `shared-history`：按单条群消息查本地共享历史附件，核对账号来源、长度和 MD5，不联网补取；XML 导出过滤凭据，二进制不导出。
- DB/WAL 一致性拷贝最多重试三次；解密及发布绑定各库各自已校验副本，不再要求所有实时源库在整个解密过程中保持静止。保留本版 SQLCipher WAL 重放与完整性检查，缺 SQLCipher 时继续明确拒绝有 WAL 的库。
- 纳入空库、全零首页及读取中截断的显式失败；保留非首页未分配全零页兼容。
- 附件访问增加快照与账号来源校验，配置缺少 db_dir 时可定位当前来源。
- 保留本版多分片 history、已有图片密钥兼容及凭据过滤；不回退到上游未过滤的原始消息导出。
- 不纳入上游重签名、Frida、进程扫描、图片密钥恢复和固定个人磁盘路径／卷标识。`setup/key/image-key` 继续拒绝。
- CLI 帮助及安装分享指令统一指向予之境仓库；补齐公开更新历史、升级检查和首次安装边界。

验证：29 项合成数据测试（原有安全检查 14 项、上游会话过滤 8 项、适配回归 7 项）；未验证真实 Windows 安装或全部微信版本，也未对本机微信应用做签名／进程变更。


## 2.0.1+yuzhijing.cached — 2026-10-31

- 对齐核查上游工具集 2026-10-21 提交 `4d7e873df5cdc835905d60bda7dc5b2223cb61f0`。该提交与 2026-09-20 的 `cli/vchat` 树均为 `1822100eb5a46b754f0f17929cc0c015d8b85f41`，没有新增上游 vchat 代码。予之境不冒充上游新版本。
- 移除 setup 重签名、Frida 重启／注入、Windows 内存扫描和原生扫描器；保留旧命令的明确拒绝提示。
- decrypt 始终只读既有 keys.json，即使底层调用传入 `cached_only=False` 也不能开启扫描。缺少密钥不自动恢复、不清空旧缓存。
- 终端、JSON、分页流和文本文件导出过滤凭据；不再导出无法解码的二进制原文；文件导出以 0600 原子写入。
- 保留既有快照／语料能力，纳入本机已修正的跨分片 history、数据库与 WAL 稳定副本解密、图片缓存读取。图片仅用既有配置。
- 更新 README、安装提示、man page 和数据布局文档，不再引导客户执行高风险初始化。

兼容性变化：首次获取密钥不再受支持；依赖未经脱敏 raw XML 或 raw_content_base64 的消费者需适配；部分 URL 查询参数被移除；缺少本机 SQLCipher 时不解密有 WAL 的库，不使用陈旧数据库回退。代码升级不自动修复旧版曾修改过的微信应用。
