#!/usr/bin/env bash
# รันบนเครื่อง Linux เช่าที่มี NVIDIA RTX (แนะนำ RTX 4090 24 GB, RAM 64 GB, ดิสก์ว่าง 100 GB ขึ้นไป)
#   ทดสอบสั้น : FRAMES=22 ./run_tela.sh
#   เต็มช็อต  : ./run_tela.sh
#   ปรับค่า   : STRENGTH=1.0 SEED=7 ./run_tela.sh
set -euo pipefail
cd "$(dirname "$0")"

FRAMES="${FRAMES:-107}"       # ต้องเป็น 17k+5 เช่น 22, 73, 107
STRENGTH="${STRENGTH:-1.5}"   # มาก = ตรงตามโครงเมือง, น้อย = AI วาดอิสระขึ้น
SEED="${SEED:-42}"
export TELA_MODELS="${TELA_MODELS:-$HOME/.tela/models}"
CN=minimax_h3_fun_controlnet_union_2.0_pruned_int8_convrot.safetensors

if ! command -v tela >/dev/null; then
  echo "ยังไม่มี tela ติดตั้งก่อนตาม https://github.com/sfumato-ai/tela#quick-install" >&2
  exit 1
fi
tela doctor
tela pull ref2va --yes        # ประมาณ 52 GB ครั้งแรกเท่านั้น
if [ ! -f "$TELA_MODELS/model_patches/$CN" ]; then   # ประมาณ 4.5 GB
  mkdir -p "$TELA_MODELS/model_patches"
  curl -fL --retry 3 -o "$TELA_MODELS/model_patches/$CN.part" \
    "https://huggingface.co/Kijai/MiniMax-H3-experimental/resolve/main/model_patches/$CN"
  mv "$TELA_MODELS/model_patches/$CN.part" "$TELA_MODELS/model_patches/$CN"
fi

mkdir -p out
tela render \
  --quant dit=int8 --quant text=int8 \
  --ref ref_layout.png:1280x704 \
  --size 1280x704 --frames "$FRAMES" --steps 20 --sampler euler --seed "$SEED" \
  --controlnet "$CN:$STRENGTH:0:0.75" --control depth.mp4 \
  --audio none --prompt @prompt.txt \
  -o "out/shot01_f${FRAMES}_s${SEED}_c${STRENGTH}.mp4"
