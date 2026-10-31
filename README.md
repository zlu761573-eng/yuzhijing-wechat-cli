# 予之境 vchat — 缓存密钥只读版

微信本地数据查询、缓存解密与导出 CLI，版本 `2.0.1+yuzhijing.cached`。

**本版本只使用本人已有的有效缓存密钥或解密快照。不会修改微信签名、扫描进程内存、注入或自动关闭／重启微信。** `setup`、`key`、`image-key` 已禁用，底层实现和原生扫描器也已移除。无密钥的新客户不能通过本版本首次提取密钥。

## 安装

需要 Python 3；已有数据必须属于本人并具有访问授权。安装无需 sudo，也无需启动微信。

```bash
git clone https://github.com/zlu761573-eng/yuzhijing-wechat-cli.git
cd yuzhijing-wechat-cli
bash install.sh
python3 -m pip install cryptography zstandard
vchat --version
vchat doctor
```

给 Agent 的安装指令：

> 安装本仓库的缓存密钥只读版 vchat。先检查 Python 和依赖，再运行 install.sh、vchat --version 和 vchat doctor。只使用本人已有数据；缺少密钥或快照时说明缺项并停止。不要使用旧版 setup、key、image-key、sudo 提权、重签名、注入或任何进程扫描工具。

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
vchat --help
```

缺少缓存、缓存无效或零匹配时停止。部分覆盖时只解密已匹配库并列出缺项，不改写密钥缓存，不代表完整同步。图片也仅使用已有图片密钥；缺少密钥时报告不可用。

`watch` 只监听已解密数据，不负责获取或刷新密钥。数据结构见 [DATA_LAYOUT.md](docs/DATA_LAYOUT.md)。

## 输出保护与范围

终端、JSON、NDJSON 分页导出、JSON/Markdown 文件会过滤常见密钥、token、ticket、Cookie、Authorization 字段、XML 凭据和 URL 查询参数。不可解码消息的原始二进制不再导出。导出文件使用 0600 权限。

这是凭据过滤，不是聊天匿名化：姓名、微信 ID、聊天正文仍可能是个人信息。不要公开原始数据库、缓存或导出文件。过滤改变了导出内容，不适合作为逐字节原始备份。

查询、缓存解密在本地运行；某些显式功能（如表情下载、首次下载语音模型）会访问网络，不属于纯离线查询。当前版本没有新增上传功能。

## 上游与验证

已核对 [上游 2026-10-21 提交](https://github.com/xiangruiai/xiangrui-toolkit/commit/4d7e873df5cdc835905d60bda7dc5b2223cb61f0)：其 vchat 目录与 9 月 20 日相同，不能把工具集更新称为微信 CLI 新版修复。此版本保留予之境快照／语料导出能力，并加入缓存模式、输出保护和本机已验证的分片读取修正。详见 [变更记录](CHANGELOG.md) 与 [安装风险核查](docs/INSTALL_RISK_AUDIT.md)。

```bash
python3 -m unittest discover -s tests -v
```

仅用于合法授权数据的个人学习研究；与腾讯无关联或授权，不承诺无账号风控。协议见 [LICENSE](LICENSE)。
