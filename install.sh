#!/bin/bash
# vchat 安装脚本（无需 sudo）
#   1. 检查 Python 3.9+
#   2. 在 ~/.local/share/vchat/venv 建独立虚拟环境，装 cryptography、zstandard
#      （Homebrew / 新版 Linux 的 Python 禁止直接 pip 装到系统，见 PEP 668）
#   3. 在 ~/.local/bin/vchat 写入启动器，固定用这个虚拟环境运行
#   4. ~/.local/bin 不在 PATH 时写入 shell 配置（可用 VCHAT_NO_PATH_EDIT=1 跳过）
#   5. 检测数据目录、提示可选依赖并自检
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VCHAT="$SCRIPT_DIR/vchat"
PYTHON="${VCHAT_PYTHON:-python3}"
VENV_DIR="${VCHAT_VENV_DIR:-$HOME/.local/share/vchat/venv}"
BIN_DIR="$HOME/.local/bin"

if [ ! -f "$VCHAT" ]; then
  echo "❌ vchat 文件不存在: $VCHAT"
  exit 1
fi

# ───────────────────────────────────────────────────────────────
# 1. Python 检查
# ───────────────────────────────────────────────────────────────
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "❌ 没找到 python3。macOS 运行 xcode-select --install 或安装 Python 3.9+ 后重试。"
  exit 1
fi
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
  echo "❌ 需要 Python 3.9+，当前: $("$PYTHON" --version 2>&1)"
  exit 1
fi
echo "✅ Python: $("$PYTHON" --version 2>&1) ($(command -v "$PYTHON"))"

# ───────────────────────────────────────────────────────────────
# 2. 独立虚拟环境 + 必需依赖
# ───────────────────────────────────────────────────────────────
if [ ! -x "$VENV_DIR/bin/python" ]; then
  mkdir -p "$(dirname "$VENV_DIR")"
  if ! "$PYTHON" -m venv "$VENV_DIR"; then
    echo "❌ 创建虚拟环境失败: $VENV_DIR"
    echo "   Debian/Ubuntu 先装 python3-venv；macOS 用官方或 Homebrew 的 Python 3。"
    exit 1
  fi
fi
VPY="$VENV_DIR/bin/python"
if [ -n "$VCHAT_SKIP_DEPS" ]; then
  echo "⚠️  VCHAT_SKIP_DEPS 已设置，跳过依赖安装（仅供离线测试；decrypt 等功能需要依赖）"
else
  echo "▶ 安装依赖 cryptography、zstandard 到 $VENV_DIR …"
  if ! "$VPY" -m pip install --disable-pip-version-check -q --upgrade cryptography zstandard; then
    echo "❌ 依赖安装失败。检查网络或 pip 镜像（可设 PIP_INDEX_URL）后重新运行 bash install.sh。"
    exit 1
  fi
  "$VPY" -c 'import cryptography, zstandard'
  echo "✅ 依赖已就绪"
fi

# ───────────────────────────────────────────────────────────────
# 3. 启动器
# ───────────────────────────────────────────────────────────────
mkdir -p "$BIN_DIR"
chmod +x "$VCHAT"
rm -f "$BIN_DIR/vchat"   # 旧版是软链，先移除再写启动器，避免写进仓库文件
cat > "$BIN_DIR/vchat" <<EOF
#!/bin/sh
# 由 yuzhijing-wechat-cli/install.sh 生成；重新安装会覆盖
exec "$VPY" "$VCHAT" "\$@"
EOF
chmod +x "$BIN_DIR/vchat"
echo "✅ vchat 启动器: $BIN_DIR/vchat"

# ───────────────────────────────────────────────────────────────
# 4. PATH
# ───────────────────────────────────────────────────────────────
PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'
NEED_NEW_SHELL=0
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
  case "$(basename "${SHELL:-}")" in
    zsh)  RC="$HOME/.zshrc" ;;
    bash) if [ "$(uname)" = Darwin ]; then RC="$HOME/.bash_profile"; else RC="$HOME/.bashrc"; fi ;;
    *)    RC="$HOME/.profile" ;;
  esac
  if [ -n "$VCHAT_NO_PATH_EDIT" ]; then
    echo "⚠️  ~/.local/bin 不在 PATH 中。请把这行加到 ${RC}："
    echo "    $PATH_LINE"
  elif [ -f "$RC" ] && grep -qF '.local/bin' "$RC"; then
    echo "ℹ️  $RC 已有 ~/.local/bin 配置，新开终端后生效。"
  else
    printf '\n# vchat (yuzhijing-wechat-cli)\n%s\n' "$PATH_LINE" >> "$RC"
    echo "✅ 已把 ~/.local/bin 加入 PATH（写入 ${RC}）"
  fi
  NEED_NEW_SHELL=1
fi

# ───────────────────────────────────────────────────────────────
# 5. 数据目录检测
#    优先级跟 vchat_core.get_data_dir() 一致：
#      VCHAT_DATA_DIR > WECHAT_DECRYPT_PATH > ~/.vchat/data > ~/Projects/wechat-decrypt
# ───────────────────────────────────────────────────────────────
DATA_DIR=""
for candidate in \
  "$VCHAT_DATA_DIR" \
  "$WECHAT_DECRYPT_PATH" \
  "$HOME/.vchat/data" \
  "$HOME/Projects/wechat-decrypt"; do
  if [ -n "$candidate" ] && [ -d "$candidate/decrypted" ]; then
    DATA_DIR="$candidate"
    break
  fi
done

echo ""
if [ -n "$DATA_DIR" ]; then
  DB_COUNT=$(find "$DATA_DIR/decrypted" -name "*.db" 2>/dev/null | wc -l | tr -d ' ')
  echo "✅ 检测到数据目录: $DATA_DIR ($DB_COUNT 个 db)"
else
  echo "ℹ️  没找到已解密的微信数据（程序已装好，这一项不影响安装）。"
  echo "    本版本只接受本人已有的解密数据或有效缓存密钥，不获取新密钥。"
  echo "    已有数据可设置 VCHAT_DATA_DIR；目录说明见 docs/DATA_LAYOUT.md。"
  echo "    无缓存密钥时无法首次解密，不要运行旧版 setup/key。"
fi

# ───────────────────────────────────────────────────────────────
# 6. 可选依赖提示（只有 voice transcribe 需要）
# ───────────────────────────────────────────────────────────────
echo ""
if ! "$VPY" -c "import whisper" 2>/dev/null; then
  echo "ℹ️  可选: openai-whisper、silk-python（仅 vchat voice transcribe 需要）"
  echo "      \"$VPY\" -m pip install openai-whisper silk-python"
fi

# ───────────────────────────────────────────────────────────────
# 7. 自检
# ───────────────────────────────────────────────────────────────
echo ""
echo "▶ 自检: $("$BIN_DIR/vchat" --version)"
echo ""
echo "✅ 安装完成。"
if [ "$NEED_NEW_SHELL" = 1 ]; then
  echo ""
  echo "▶ 当前终端还认不到 vchat：新开一个终端窗口，或先运行"
  echo "    export PATH=\"\$HOME/.local/bin:\$PATH\""
fi
echo ""
echo "▶ 接着试试："
echo "    vchat doctor            # 检查数据完整性"
echo "    vchat ls 20             # 最近 20 个会话（需已有数据）"
echo "    vchat --help            # 看全部子命令"
echo ""
echo "▶ 已有有效缓存密钥：vchat decrypt --cached-only"
echo "   缺少密钥时停止或报告未覆盖，不扫描、不重启、不修改微信。"
echo ""
echo "▶ 装 shell completion (可选)："
echo "    bash: vchat completion bash > ~/.local/share/bash-completion/completions/vchat"
echo "    zsh:  vchat completion zsh  > \"\${fpath[1]}/_vchat\""
echo "    fish: vchat completion fish > ~/.config/fish/completions/vchat.fish"
