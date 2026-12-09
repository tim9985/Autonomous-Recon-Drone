#!/bin/bash
# apply.sh — 서버반영_1127 꾸러미를 관제 서버 저장소에 한 번에 반영
#   사용  bash apply.sh <저장소 경로>        (예: bash apply.sh ~/capstone1_project)
#   하는 일  ① seonghun 최신 받기 ② 패치 0001 · 0002 적용 (git am · 커밋 2개)
#           ③ models/det_verify → server/data/models/det_verify 복사 ④ 컴파일 확인
#   안 하는 일  push · .env 수정 · 컨테이너 재시작 (README 「반영 뒤」 순서대로 직접)
set -euo pipefail
PKG="$(cd "$(dirname "$0")" && pwd)"; REPO="${1:?저장소 경로를 주세요}"
cd "$REPO"
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "❌ 커밋 안 된 변경이 있음 — 먼저 정리"; exit 1; }
git fetch origin seonghun && git checkout seonghun && git merge --ff-only origin/seonghun
if git log --oneline -20 | grep -q "탐지 2차 확인 그림자"; then echo "이미 적용됨 — 패치 건너뜀"
else git am --3way "$PKG"/0001-*.patch "$PKG"/0002-*.patch || { echo "❌ 충돌 — git am --abort 후 알려 주세요"; exit 1; }; fi
if [ -d "$PKG/models/det_verify" ]; then
  grep -qx "server/data/models/det_verify/" .git/info/exclude 2>/dev/null || echo "server/data/models/det_verify/" >> .git/info/exclude   # 6 GB · git 에 안 들어가게 (이 서버만)
  mkdir -p server/data/models/det_verify && cp -rn "$PKG/models/det_verify/." server/data/models/det_verify/
  echo "2차 확인 모델 복사 · $(du -sh server/data/models/det_verify | cut -f1)"
fi
python3 -m compileall -q server/app >/dev/null && echo "컴파일 OK"
git log --oneline -3
echo "✅ 끝 — 다음: README 「반영 뒤」 (vision 이미지 다시 빌드 · field-vision 재시작 · 첫 로그 확인)"
