#!/usr/bin/env bash
# 一言伪服务端 CLI —— 用 curl 调 GitHub Pages 上的随机池
#
#   bash yiyan.sh              # 随机一句（全集）
#   bash yiyan.sh d            # 文学类随机一句
#   bash yiyan.sh i 5          # 诗词类随机 5 句
#   bash yiyan.sh len-17-32    # 17–32 字的随机一句
#
#   source yiyan.sh && yiyan d 3      # 也可以当函数用
#
# 环境变量 YIYAN_BASE 可指向自建镜像（默认官方 Pages）。

YIYAN_BASE="${YIYAN_BASE:-https://2099742859-lgtm.github.io/yiyan/api/v1}"

yiyan() {
  local pool="${1:-all}" count="${2:-1}" dir slots i
  case "$pool" in
    all)        dir="all";              slots=64 ;;
    len-*)      dir="len/${pool#len-}"; slots=16 ;;
    [a-l])      dir="$pool";            slots=32 ;;
    *)
      echo "用法: yiyan [a-l|all|len-0-16|len-17-32|len-33-255] [条数]" >&2
      return 2
      ;;
  esac

  for ((i = 0; i < count; i++)); do
    curl -sS --max-time 15 \
      "$YIYAN_BASE/rand/$dir/$(printf '%02d' $((RANDOM % slots + 1))).json"
    echo
  done
}

# 直接执行（非 source）时跑一次
if [ "${BASH_SOURCE[0]}" = "${0}" ]; then
  command -v curl >/dev/null || { echo "需要 curl" >&2; exit 1; }
  yiyan "$@"
fi
