#!/bin/bash
# after_l.sh — chain_l 끝난 뒤 L · P 모델을 11-27 해질녘 평가셋 D (test_real_d · 참고 · 장소 겹침) 로도 잼 (11-27 · 체인 실행 중이라 따로)
cd /home/se/JupyterLAB/Capstone/drone_yolo
P=/home/se/miniconda3/envs/drone/bin/python
while kill -0 1554659 2>/dev/null; do sleep 300; done
for m in l_f91_swa15 l_f92_swa15 p_f91_swa15 p_f92_swa15; do
  [ -f runs_person/$m/weights/best.pt ] || continue
  $P eval_test_v2.py --weights runs_person/$m/weights/best.pt --data data/test_real_d --tag test_real_d --merge edge --ignore data/test_real_d/ignore.json --op-conf 0.20 >> logs/real_d_eval.log 2>&1
  echo "[$(TZ=Asia/Seoul date '+%F %T') KST]    $m 해질녘 D $(awk -F, 'NR==2{print $3" (재현율 "$4" · 빈 장 헛 "$6")"}' metrics/test_real_d_edge_ign_$m.csv)" | tee -a logs/QUEUE.md metrics/AUTO_RESULT_l.md
done
