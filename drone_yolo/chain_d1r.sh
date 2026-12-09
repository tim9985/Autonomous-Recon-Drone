#!/bin/bash
# chain_d1r.sh — 11-24 밤 D1 (실기체 데이터로 처음부터 다시 학습) 1회 · 판정 = _학습 큐 「11-08 D1」 (반복 2 → 1 로 줄임 · 다음 날 08 시 마감)
#   데이터  configs/d1_flights.json — 운동장 1차 (11-23 · A) + 해질녘 코트 1편 (11-24 · B · 빈 장면) · 라벨 = 배포 모델 + 추적 + 눈 판정 (real1124_*.py)
#           train_d1_f91 = train_v12_f91 17,671 + 실기체 창 1,366 × 3 (몫 0.188 · 음성 6.2 %)
#   학습    COCO YOLO11m 부터 v12 와 같은 설정 30 에폭 → 에폭 15~29 넓은 평균 (swa15 · 배포 방식)
#   평가    세 공개 평가셋 · 도로 헛탐지 · 누움 묶음 · 실기체 C (data/test_real_c · READY 있을 때) → 평균[v12 swa15 3회] 대비
#   끝      pack_d1.sh 가 있으면 꾸러미 · 드라이브 업로드
cd /home/se/JupyterLAB/Capstone/drone_yolo
P=/home/se/miniconda3/envs/drone/bin/python; Q=logs/QUEUE.md; R=metrics/AUTO_RESULT_d1.md; IGN=data/test_v2/ignore_v1.json
log(){ echo "[$(TZ=Asia/Seoul date '+%F %T') KST] $*" | tee -a $Q $R; }
ap(){ awk -F, 'NR==2{print $3}' "$1" 2>/dev/null; }
name=d1_f91; m=${name}_swa15
A="--stage 1 --hyp configs/hyp/v6_oblique.yaml --weights yolo11m.pt --name $name --epochs 30 --data configs/data_d1_f91.yaml"

log "chain_d1r 시작 — $name (train_v12_f91 + 실기체 창 1,366 × 3 · 몫 0.188 · 음성 6.2 %) · 회당 ≈ 8.5 h"
if ! $P train_person.py $A --smoke >> logs/d1_${name}_smoke.log 2>&1; then log "   ❌ 연기 실행 실패 — logs/d1_${name}_smoke.log"; exit 1; fi
log "   연기 통과 ($(grep -o '1에폭[^·]*' logs/d1_${name}_smoke.log | tail -1))"
if ! $P train_person.py $A --set save_period=1 >> logs/d1_${name}_train.log 2>&1; then log "   ❌ $name 학습 실패 — logs/d1_${name}_train.log"; exit 1; fi
log "   $name 학습 끝"
$P swa_wide.py $name 15 >> $Q 2>&1
$P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_obl --mode single --tag test_obl >> logs/d1_$m.log 2>&1
$P eval_test_v2.py --weights runs_person/$m/weights/best.pt --merge edge --ignore $IGN >> logs/d1_$m.log 2>&1
$P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_kr --tag test_kr --merge edge >> logs/d1_$m.log 2>&1
$P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_auair --tag test_auair --boot 0 >> logs/d1_$m.log 2>&1
log "   $m AP50 obl $(ap metrics/test_obl_$m.csv) · v2 edge+무시 $(ap metrics/test_v2_edge_ign_$m.csv) · kr edge $(ap metrics/test_kr_edge_$m.csv) · 도로 오탐 $(awk -F, 'NR==2{print $6}' metrics/test_auair_$m.csv) 건/장"
$P lying_bench.py $m 2>&1 | grep -v -i warn | tail -1 | tee -a $Q $R
for t in test_obl test_v2_edge_ign test_kr_edge; do
  $P compare_means.py --tag $t v12_f91_swa15,v12_f92_swa15,v12_f93_swa15 $m 2>&1 | tail -1 | tee -a $Q $R; done
if [ -f data/test_real_c/READY ]; then
  for b in v12_f91_swa15 v12_f92_swa15 v12_f93_swa15 $m; do
    [ -f metrics/test_real_c_edge_ign_$b.csv ] || $P eval_test_v2.py --weights runs_person/$b/weights/best.pt --data data/test_real_c --tag test_real_c --merge edge --ignore data/test_real_c/ignore.json --op-conf 0.20 >> logs/d1_real_$b.log 2>&1
    log "   $b 실기체 C AP50 $(ap metrics/test_real_c_edge_ign_$b.csv)"; done
  $P compare_means.py --tag test_real_c_edge_ign v12_f91_swa15,v12_f92_swa15,v12_f93_swa15 $m 2>&1 | tail -1 | tee -a $Q $R
else log "   실기체 C 평가셋 준비 안 됨 (READY 없음) — 손으로"; fi
log "chain_d1r 학습 · 평가 끝 — 판정 _학습 큐 「11-08 D1」"
[ -f pack_d1.sh ] && bash pack_d1.sh >> logs/pack_d1.log 2>&1 && log "   꾸러미 · 업로드 끝 (logs/pack_d1.log)"
