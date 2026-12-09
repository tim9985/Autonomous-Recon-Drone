#!/bin/bash
# chain_l.sh — 11-27 S0 · L · P (판정 = obsidian `_학습 큐` 「11-27 L」 · 결과 보기 전에 적음 · 일 15:00 전 끝)
#   S0  v12 세 회 (f91 · f92 · f93 swa15) 가중치 평균 — 학습 없음 · 평가만
#   C3  실기체 C 중복 15장 뺀 105장 — 지난 모델 모두 다시 잼 (같은 잣대)
#   L   v12 + 실기체 A 양성 창 × 1 (5.9 %) · 음성 없음 × 2 회 · P = × 3 (15.8 %) · 음성 없음 × 2 회
cd /home/se/JupyterLAB/Capstone/drone_yolo
P=/home/se/miniconda3/envs/drone/bin/python; Q=logs/QUEUE.md; R=metrics/AUTO_RESULT_l.md; IGN=data/test_v2/ignore_v1.json
log(){ echo "[$(TZ=Asia/Seoul date '+%F %T') KST] $*" | tee -a $Q $R; }
ap(){ awk -F, 'NR==2{print $3}' "$1" 2>/dev/null; }
c3(){ local m=$1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_real_c3 --tag test_real_c3 --merge edge --ignore data/test_real_c3/ignore.json --op-conf 0.20 >> logs/l_$m.log 2>&1
  log "   $m 실기체 C3 $(ap metrics/test_real_c3_edge_ign_$m.csv) (재현율 $(awk -F, 'NR==2{print $4}' metrics/test_real_c3_edge_ign_$m.csv) · 빈 장 헛 $(awk -F, 'NR==2{print $6}' metrics/test_real_c3_edge_ign_$m.csv))"; }
ev(){ local m=$1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_obl --mode single --tag test_obl >> logs/l_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --merge edge --ignore $IGN >> logs/l_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_kr --tag test_kr --merge edge >> logs/l_$m.log 2>&1
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_auair --tag test_auair --boot 0 >> logs/l_$m.log 2>&1
  log "   $m AP50 obl $(ap metrics/test_obl_$m.csv) · v2 $(ap metrics/test_v2_edge_ign_$m.csv) · kr $(ap metrics/test_kr_edge_$m.csv) · 도로 헛 $(awk -F, 'NR==2{print $6}' metrics/test_auair_$m.csv)"
  c3 $m
  $P lying_bench.py $m 2>&1 | grep -v -i warn | tail -1 | tee -a $Q $R; }
run(){ local name=$1 data=$2; local m=${name}_swa15
  local A="--stage 1 --hyp configs/hyp/v6_oblique.yaml --weights yolo11m.pt --name $name --epochs 30 --data $data"
  log "$name 시작 ($data)"
  if ! $P train_person.py $A --smoke >> logs/l_${name}_smoke.log 2>&1; then log "   ❌ $name 연기 실패 — logs/l_${name}_smoke.log"; return 1; fi
  if ! $P train_person.py $A --set save_period=1 >> logs/l_${name}_train.log 2>&1; then log "   ❌ $name 학습 실패 — logs/l_${name}_train.log"; return 1; fi
  log "   $name 학습 끝"; $P swa_wide.py $name 15 >> $Q 2>&1; ev $m; }

log "chain_l 시작 — S0 → C3 다시 재기 → l_f91 → l_f92 → p_f91 → p_f92 (일 05시쯤 끝 예정)"
$P soup.py soup_v12x3 v12_f91_swa15 v12_f92_swa15 v12_f93_swa15 >> $Q 2>&1 && ev soup_v12x3
for m in v12_f91_swa15 v12_f92_swa15 v12_f93_swa15 d1_f91_swa15 d1_f92_swa15 h_f91_swa15 h_f92_swa15 dh_f91_swa15; do c3 $m; done
run l_f91 configs/data_l_f91.yaml
run l_f92 configs/data_l_f92.yaml
run p_f91 configs/data_p_f91.yaml
run p_f92 configs/data_p_f92.yaml
log "chain_l 끝 — 판정 (「11-27 L」)"
