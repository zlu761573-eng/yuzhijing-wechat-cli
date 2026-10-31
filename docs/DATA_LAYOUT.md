# vchat 期望的数据目录布局

> 本版本查询已有兼容快照，也可使用本人已有的有效 keys.json 解密本地库；不获取新密钥。
> 目录名相同不代表数据库表结构兼容，请以 doctor 和实际查询验证。

## 数据根目录

由环境变量决定，按下列优先级查找：

1. `$VCHAT_DATA_DIR`（推荐显式设）
2. `$WECHAT_DECRYPT_PATH`（旧名兼容）
3. `~/.vchat/data`（如存在则用）
4. `~/Projects/wechat-decrypt`（旧默认值兼容）

下文里用 `$DATA_DIR` 指代这个根目录。

## 目录结构

```
$DATA_DIR/
├── decrypted/                  # ← vchat 真正读的就是这一层
│   ├── contact/
│   │   └── contact.db          # 必需 · 联系人 + 群成员
│   ├── session/
│   │   └── session.db          # 必需 · 最近会话索引
│   ├── message/
│   │   ├── message_0.db        # 必需 · 消息分片 0（一定存在）
│   │   ├── message_1.db        # 可选 · 消息分片 1（如果聊天多就有）
│   │   ├── message_N.db        # 可选 · 更多分片
│   │   └── media_0.db          # 可选 · 媒体/语音元数据
│   ├── head_image/
│   │   └── head_image.db       # 可选 · 头像（avatar 子命令需要）
│   ├── favorite/
│   │   └── favorite.db         # 可选 · 收藏夹
│   └── sns/
│       └── sns.db              # 可选 · 朋友圈
├── decoded_voices/             # vchat voice transcribe 自动生成
├── voice_transcriptions.json   # 转写缓存（自动写）
└── config.json                 # 可选 · 朋友圈图片解密需要（image_aes_key 等）
```

## 验证

```bash
vchat doctor
```

会列出每个 db 是否到位，以及缺失的影响。

## 已有产物的兼容性

本工具面向微信 4.x 的数据库结构。不能仅重命名旧版 MSG.db / MicroMsg.db 就视为兼容；迁移需要验证表和字段。不要为适配运行旧版密钥提取流程。

`keys.json` 使用数据库相对路径到 64 位十六进制密钥的映射；文件仅在本机保留，建议权限 0600。

有有效缓存时：`vchat decrypt --cached-only --snapshot-root ~/.vchat/snapshots`。
已绑定快照时，查询以已发布快照为准；无效快照不会退回到其他账号目录。

## 自定义路径

如果不想用默认路径，显式设：

```bash
export VCHAT_DATA_DIR=/Volumes/External/wechat-backup-2026Q2
# 然后期望下面这个目录存在：
# /Volumes/External/wechat-backup-2026Q2/decrypted/...
```

写到 `~/.zshrc` / `~/.bash_profile` 持久化。

## 多账号

vchat 一次只看一个数据目录。多账号的话起多个目录，用 shell 函数切：

```bash
# ~/.zshrc
vchat-main()  { VCHAT_DATA_DIR=~/.vchat/main  vchat "$@"; }
vchat-alt()   { VCHAT_DATA_DIR=~/.vchat/alt   vchat "$@"; }
```

## 数据安全提醒

- `decrypted/` 下全是明文聊天记录，**别上传 GitHub / iCloud**
- 项目自带 `.gitignore` 已忽略 `*.db` / `decrypted/` / 转写缓存
- 真要备份就压缩加密一份放冷存储
