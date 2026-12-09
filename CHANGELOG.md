# 变更记录

## 2.1.0 · 完整版（对齐上游）— 2026-12-09

- 按 luluz 明确授权，把本仓库代码对齐到**上游祥瑞最新公开版**（`xiangruiai/xiangruiai-toolkit` 的 `cli/vchat`，适配微信 4.1.8x），恢复完整的取密钥能力：`setup`、`key`、`image-key`，macOS/Windows 内存扫描与 Frida 注入。此前 10-31 起的"仅缓存密钥只读版"删减全部回退。
- 读取能力完整：聊天/联系人/群/朋友圈/公众号/视频号/语音/图片/导出/语料，60+ 子命令。
- 品牌改为予之境维护，命令行与文档 URL 指向本仓库；**保留原作者李祥瑞 (Larkin0302) 的 MIT 署名**（LICENSE 同时署予之境）。上游个人示例数据与品牌标识不随入。
- 安装修复并入：`install.sh` 在 `~/.local/share/vchat/venv` 建虚拟环境装依赖（含尽量安装 frida）、写 `~/.local/bin/vchat` 启动器、自动配 PATH、macOS 尝试编译原生扫描器；修掉旧版 `pip install` 到系统 Python 触发 PEP 668 失败、以及 `vchat` 不在 PATH 的问题。README 重写为完整版的真实说明与安全须知。
- 安全须知：`setup`/`key` 会扫描微信进程、Frida 注入、codesign 重签名并可能重启微信；仅限在本人电脑、对本人微信使用。

> 注：取密钥、注入、原生编译需各自环境（frida、Xcode 命令行工具、codesign/SIP、对应微信版本），本次未在任何机器上实际执行取密钥；首次取密钥由使用者在自己机器上自行验证。

## 历史（缓存密钥只读版，已回退）

更早的 `2.0.1+yuzhijing.cached` / `2.1.0+yuzhijing.cached` 曾移除取密钥、改为只用已有缓存密钥并做输出过滤。该方向已按 luluz 要求回退为上文的完整版。相关提交仍在 git 历史中。
