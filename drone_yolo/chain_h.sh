#!/bin/bash
# chain_h.sh — 11-25 H 오답노트 × 2 · D1 반복 · D1+H · 판정 = obsidian `_학습 큐` 「11-25 H」 (결과 보기 전에 적음)
#   h_f91 · h_f92 = v12 목록 + 실기체 헛탐지 중심 창 410 × 2 · d1_f92 = D1 반복 · dh_f91 = D1 + 창 × 1 (참고)
#   모두 COCO YOLO11m · v12 와 같은 설정 30 에폭 → 에폭 15~29 넓은 평균 (swa15) → 평가 (공개 3셋 · 도로 · 누움 · 실기체 C)
#   판정은 C 정답 보강 뒤 따로 (judge_h.sh) — 이 체인은 학습 · 평가만
cd /home/se/JupyterLAB/Capstone/drone_yolo
P=/home/se/miniconda3/envs/drone/bin/python; Q=logs/QUEUE.md; R=metrics/AUTO_RESULT_h.md; IGN=data/test_v2/ignore_v1.json
log(){ echo "[$(TZ=Asia/Seoul date '+%F %T') KST] $*" | tee -a $Q $R; }
ap(){ awk -F, 'NR==2{print $3}' "$1" 2>/dev/null; }

run(){ local name=$1 data=$2; local m=${name}_swa15
  local A="--stage 1 --hyp configs/hyp/v6_oblique.yaml --weights yolo11m.pt --name $name --epochs 30 --data $data"
  log "$name 시작 ($data)"
  if ! $P train_person.py $A --smoke >> logs/h_${name}_smoke.log 2>&1; then log "   ❌ $name 연기 실패 — logs/h_${name}_smoke.log"; return 1; fi
  if ! $P train_person.py $A --set save_period=1 >> logs/h_${name}_train.log 2>&1; then log "   ❌ $name 학습 실패 — logs/h_${name}_train.log"; return 1; fi
  log "   $name 학습 끝"
  $P swa_wide.py $name 15 >> $Q 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_obl --mode single --tag test_obl >> logs/h_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --merge edge --ignore $IGN >> logs/h_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_kr --tag test_kr --merge edge >> logs/h_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_auair --tag test_auair --boot 0 >> logs/h_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_real_c --tag test_real_c --merge edge --ignore data/test_real_c/ignore.json --op-conf 0.20 >> logs/h_$m.log 2>&1
  log "   $m AP50 obl $(ap metrics/test_obl_$m.csv) · v2 $(ap metrics/test_v2_edge_ign_$m.csv) · kr $(ap metrics/test_kr_edge_$m.csv) · 도로 헛 $(awk -F, 'NR==2{print $6}' metrics/test_auair_$m.csv) · 실기체 C $(ap metrics/test_real_c_edge_ign_$m.csv) (재현율 $(awk -F, 'NR==2{print $4}' metrics/test_real_c_edge_ign_$m.csv) · 빈 장 헛 $(awk -F, 'NR==2{print $6}' metrics/test_real_c_edge_ign_$m.csv))"
  $P lying_bench.py $m 2>&1 | grep -v -i warn | tail -1 | tee -a $Q $R
}

log "chain_h 시작 — h_f91 → h_f92 → d1_f92 → dh_f91 (회당 7~9 h · 금 07시 끝 예정)"
run h_f91 configs/data_h_f91.yaml
run h_f92 configs/data_h_f92.yaml
run d1_f92 configs/data_d1_f92.yaml
run dh_f91 configs/data_dh_f91.yaml
log "chain_h 끝 — C 정답 보강 → judge (「11-25 H」)"
