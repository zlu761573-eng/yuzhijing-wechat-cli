# 予之境 vchat — 缓存密钥只读版

微信本地数据查询、缓存解密与导出 CLI，版本 `2.1.0+yuzhijing.cached`。

**本版本只使用本人已有的有效缓存密钥或解密快照。不会修改微信签名、扫描进程内存、注入或自动关闭／重启微信。** `setup`、`key`、`image-key` 已禁用，底层实现和原生扫描器也已移除。无密钥的新客户不能通过本版本首次提取密钥。

## 获取与分享

本仓库由予之境维护。当前经维护者授权临时公开，朋友安装完成后可恢复私有；恢复后，后续 `git pull` 需要访问权限。

**新电脑可以安装程序，但没有本人已有的密钥或兼容解密快照，就不能首次读取聊天记录。安装成功不等于完成微信数据接入。请勿发送自己的密钥、数据库或聊天记录给朋友。**

## 安装

需要 macOS 或 Linux、git、Python 3.9+，安装时能联网下载 Python 依赖；已有数据必须属于本人并具有访问授权。安装无需 sudo，也无需启动微信。

```bash
git clone https://github.com/zlu761573-eng/yuzhijing-wechat-cli.git
cd yuzhijing-wechat-cli
bash install.sh
~/.local/bin/vchat --version
~/.local/bin/vchat doctor
```

`install.sh` 做三件事：

1. 在 `~/.local/share/vchat/venv` 建独立虚拟环境，装好 `cryptography`、`zstandard`。**不要再手动 `pip install` 到系统 Python**：Homebrew 和新版 Linux 的 Python 会报 `externally-managed-environment` 拒绝安装（PEP 668），这是旧版安装说明一直失败的主要原因。
2. 在 `~/.local/bin/vchat` 写入启动器，固定用上面的虚拟环境运行。
3. `~/.local/bin` 不在 PATH 时，写入 `~/.zshrc`（bash 为 `~/.bash_profile` 或 `~/.bashrc`）。**当前终端要新开窗口后才能直接输入 `vchat`**，在此之前用完整路径 `~/.local/bin/vchat`。不想改 shell 配置时用 `VCHAT_NO_PATH_EDIT=1 bash install.sh`。

`vchat doctor` 显示 “decrypted 不存在”（退出码 66）表示程序已装好，只是这台电脑还没有本人的解密数据，不是安装失败。

| 现象 | 处理 |
|---|---|
| `command not found: vchat` | 新开终端；或运行 `export PATH="$HOME/.local/bin:$PATH"`；或用 `~/.local/bin/vchat` |
| `git clone` 要求登录 | 仓库当前不是公开状态，需要维护者授权 |
| `没找到 python3` | macOS 运行 `xcode-select --install`；Linux 安装 `python3` 和 `python3-venv` |
| `依赖安装失败` | 检查网络；国内可先 `export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple` 再重跑 `bash install.sh` |
| 按旧说明装过 | `git pull && bash install.sh`，启动器会替换旧的软链 |

更新：`cd yuzhijing-wechat-cli && git pull && bash install.sh`。卸载：删除 `~/.local/bin/vchat`、`~/.local/share/vchat/` 和仓库目录；`~/.vchat/data` 是你自己的数据，自行决定是否保留。

给 Agent 的安装指令：

> 安装本仓库的缓存密钥只读版 vchat：clone 后运行 bash install.sh，再运行 ~/.local/bin/vchat --version 和 ~/.local/bin/vchat doctor。不要手动 pip install 到系统 Python。只使用本人已有数据；缺少密钥或快照时说明缺项并停止。不要使用旧版 setup、key、image-key、sudo 提权、重签名、注入或任何进程扫描工具。

旧用户升级代码不会自动还原以前已改动过的微信应用。若旧版曾修改签名，应单独核对官方应用完整性；不要把代码升级当成原包修复。

## 已有密钥／数据的使用方式

默认数据目录 `~/.vchat/data`；可用 `VCHAT_DATA_DIR` 显式指定。`keys.json` 与图片 `config.json` 属于本机凭据，请保留在数据目录中，不要提交仓库或交给他人。

```bash
# 仅从已有 keys.json 读取；即使省略 --cached-only 也不会扫描进程
vchat decrypt --cached-only --snapshot-root ~/.vchat/snapshots
vchat doctor
vchat ls 20
vchat history "某群" -n 200
vchat --json history "某人" -n 50
vchat export "某人" --md
vchat corpus stats
# 指定会话导出只接受精确 ID，游标与会话绑定
vchat corpus export --conversation '10000000001@chatroom' --stream
# 核查群消息引用的共享历史；只处理微信已保存的附件
vchat shared-history '示例群' --local-id 123
vchat --help
```

缺少缓存、缓存无效或零匹配时停止。部分覆盖时只解密已匹配库并列出缺项，不改写密钥缓存，不代表完整同步。图片也仅使用已有图片密钥；缺少密钥时报告不可用。共享历史附件先校验长度和 MD5；显式导出的 XML 会过滤凭据，文件名标明 redacted，MD5 指原始载荷。无法过滤的二进制只报告核查状态，不导出原始载荷。

`watch` 只监听已解密数据，不负责获取或刷新密钥。数据结构见 [DATA_LAYOUT.md](docs/DATA_LAYOUT.md)。

## 输出保护与范围

终端、JSON、NDJSON 分页导出、JSON/Markdown 文件会过滤常见密钥、token、ticket、Cookie、Authorization 字段、XML 凭据和 URL 查询参数。不可解码消息的原始二进制不再导出。导出文件使用 0600 权限。

这是凭据过滤，不是聊天匿名化：姓名、微信 ID、聊天正文仍可能是个人信息。不要公开原始数据库、缓存或导出文件。过滤改变了导出内容，不适合作为逐字节原始备份。

查询、缓存解密在本地运行；某些显式功能（如表情下载、首次下载语音模型）会访问网络，不属于纯离线查询。当前版本没有新增上传功能。

## 上游与验证

已对比 [祥瑞公开版 2.1.0（2026-11-11 同步提交）](https://github.com/xiangruiai/xiangruiai-toolkit/commit/08bfad2ee3645b28e11412ce5daa830c3ec2947b)。本版移植精确会话导出、共享历史附件核查、捕获重试和损坏检测；保留已有跨分片查询、DB/WAL 一致性、只读缓存密钥及输出过滤。上游固定的个人磁盘路径和标识不进入本版，快照目录继续可配置。

完整公开提交时间线、每次更新思路、采纳与排除理由，以及微信升级后的检查方法，见 [上游同步与兼容性说明](docs/UPSTREAM_SYNC.md)。上游私有开发过程不可见，无法声称还原每一次内部更新。当前版本通过合成数据测试，未在本次操作中扫描微信进程、刷新真实聊天库或验证所有微信版本。

```bash
python3 -m unittest discover -s tests -v
```

仅用于合法授权数据的个人学习研究；与腾讯无关联或授权，不承诺无账号风控。协议见 [LICENSE](LICENSE)。
