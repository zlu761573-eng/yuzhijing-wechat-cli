# 予之境 vchat — 微信本地数据查询 / 解密 / 导出 CLI

版本 `2.1.0`。查询、解密、导出**本机本人**微信的本地数据：聊天记录、联系人、群、朋友圈、公众号文章、视频号、语音、图片等 60+ 子命令。

> 原作者 **李祥瑞 (Larkin0302)**，基于其公开的 MIT 项目；本仓库由**予之境**维护、打包。协议与署名见 [LICENSE](LICENSE)。

## ⚠️ 用途与安全须知（务必先读）

- **仅供个人学习研究，只能处理你自己拥有合法访问权的微信数据。** 严禁用于他人微信、商业批量采集、监控他人。
- **这是完整版，带"取密钥"能力。** 当本机还没有解密密钥时，`setup` / `key` 会**扫描微信进程内存、用 Frida 注入微信、对微信做 codesign 重签名，并可能重启微信**，以取出 SQLCipher 解密密钥。这些动作会改动本机微信应用，请在**你自己的电脑、你自己的微信**上使用，并自行承担后果。
- 所有处理在本地完成，不上传任何数据。微信、WeChat、SQLCipher 等名称归各自持有人所有，本项目与腾讯无关联、未获授权。
- 导出文件可能包含聊天正文、微信 ID 等个人信息，也可能包含密钥/token，请勿公开原始数据库、缓存或导出文件。

## 安装

需要 macOS 或 Linux、git、Python 3.9+，安装时能联网下载依赖。安装本身无需 sudo；只有首次 `setup` 取密钥才需要 sudo。

```bash
git clone https://github.com/zlu761573-eng/yuzhijing-wechat-cli.git
cd yuzhijing-wechat-cli
bash install.sh
~/.local/bin/vchat --version
```

`install.sh` 会：

1. 在 `~/.local/share/vchat/venv` 建独立虚拟环境，装 `cryptography`、`zstandard`，并尽量装 `frida`（取密钥用）。**不要手动 `pip install` 到系统 Python**：Homebrew 和新版 Linux 的 Python 会按 PEP 668 报 `externally-managed-environment` 拒绝——这是旧版安装说明失败的主因。
2. 在 `~/.local/bin/vchat` 写启动器，固定用上面的虚拟环境。
3. `~/.local/bin` 不在 PATH 时写入 `~/.zshrc`（bash 为 `~/.bash_profile`／`~/.bashrc`）。**当前终端要新开窗口后才能直接输入 `vchat`**；在此之前用完整路径 `~/.local/bin/vchat`。用 `VCHAT_NO_PATH_EDIT=1 bash install.sh` 可跳过改配置。
4. macOS 上尝试编译原生扫描器（`vchat_native`）。缺 Xcode 命令行工具时会提示，不影响只读查询。

| 现象 | 处理 |
|---|---|
| `command not found: vchat` | 新开终端；或 `export PATH="$HOME/.local/bin:$PATH"`；或用 `~/.local/bin/vchat` |
| `没找到 python3` | macOS 跑 `xcode-select --install`；Linux 装 `python3`、`python3-venv` |
| `依赖安装失败` | 查网络；国内可先 `export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple` 再重跑 `bash install.sh` |
| `frida 没装上` | 只影响取密钥；可单独 `~/.local/share/vchat/venv/bin/python -m pip install frida` |
| 按旧说明装过 | `git pull && bash install.sh`，启动器会替换旧软链 |

更新：`git pull && bash install.sh`。卸载：删 `~/.local/bin/vchat`、`~/.local/share/vchat/` 和仓库目录；`~/.vchat/data` 是你的数据，自行决定去留。

## 首次取密钥与解密（本机本人微信）

本机还没有解密数据时：

```bash
sudo vchat setup        # macOS：codesign + 取密钥 + 解密本地 db
vchat doctor            # 检查数据完整性
```

`setup` 会改动微信签名并可能重启微信（见上文安全须知）。你自己已有解密数据的话，设 `VCHAT_DATA_DIR` 指向它即可，`doctor` 报 `decrypted 不存在`（退出码 66）表示数据尚未接入，不是安装失败。

## 已有数据后的常用查询

```bash
vchat ls 20                     # 最近 20 个会话
vchat history "某群" -n 200      # 某会话最近 200 条
vchat --json history "某人" -n 50
vchat export "某人" --md         # 导出 markdown
vchat sns-ls 50                 # 朋友圈最近 50 条
vchat biz-ls 20                 # 公众号文章最新 20 条
vchat finder                    # 关注的视频号
vchat corpus stats              # 全库语料统计
vchat --help                    # 全部子命令
```

## 测试

```bash
python3 -m unittest discover -s tests -v
```

仅用于合法授权数据的个人学习研究；与腾讯无关联或授权，不承诺无账号风控。
