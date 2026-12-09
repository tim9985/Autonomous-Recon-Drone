#!/bin/bash
# pack_d1.sh — 실기체 비전 인계 꾸러미 (제 2 서버 = 데스크톱 RTX 4080 SUPER · seonghun d6d5de7 기준) → 드라이브 「비젼/실기체_비전_인계_1125」
#   들어가는 것: d1_f91_swa15 · v12_f91_swa15 (되돌리기용) · active.json (판정 통과 모델) · posture · color · verify_v14 · 수치 · README
cd /home/se/JupyterLAB/Capstone/drone_yolo
P=/home/se/miniconda3/envs/drone/bin/python; D=runs_person/_pack_d1_real; rm -rf $D; mkdir -p $D/metrics
$P - << 'EOF'
import csv, json, numpy as np
from pathlib import Path
M=Path('metrics'); B=['v12_f91_swa15','v12_f92_swa15','v12_f93_swa15']; d='d1_f91_swa15'
def ap(t,m,col='AP50'):
    f=M/f'{t}_{m}.csv'
    return float(next(csv.DictReader(open(f)))[col]) if f.exists() else None
rows=[]; ok=True; why=[]
for t in ['test_real_c_edge_ign','test_obl','test_v2_edge_ign','test_kr_edge']:
    b=[ap(t,m) for m in B]; b=[x for x in b if x is not None]; v=ap(t,d)
    if v is None or not b: rows.append((t,None,None,None)); ok=False; why.append(f'{t} 없음'); continue
    diff=v-np.mean(b); rows.append((t,round(np.mean(b),4),v,round(diff*100,1)))
    if t=='test_real_c_edge_ign' and diff<=0.034: ok=False; why.append(f'실기체 C +{diff*100:.1f}%p ≤ 3.4 (반복 폭)')
    if t!='test_real_c_edge_ign' and diff<-0.02: ok=False; why.append(f'{t} {diff*100:.1f}%p 손해')
road=ap('test_auair',d,'fp_per_neg_frame') if (M/f'test_auair_{d}.csv').exists() else None
try: road=float(next(csv.DictReader(open(M/f'test_auair_{d}.csv'))).get('fp_per_neg_frame') or 'nan')
except Exception: pass
fpc={m:ap('test_real_c_edge_ign',m,'fp_per_neg_frame') for m in B+[d]}
rb=ap('test_auair','v12_f91_swa15','fp_per_neg_frame')
if road is not None and road==road and rb and road>max(1.0,rb+0.2): ok=False; why.append(f'도로 헛 {road:.2f} (v12 {rb:.2f})')
if fpc.get(d) and fpc[d]>1.0: ok=False; why.append(f'실기체 빈 장 헛 {fpc[d]:.2f} > 1')
json.dump({'pass':ok,'why':why,'rows':rows,'road_fp':road,'real_empty_fp':fpc},open('runs_person/_pack_d1_real/metrics/judge.json','w'),ensure_ascii=False,indent=1)
print('PASS' if ok else 'FAIL', why)
EOF
ACT=$($P -c "import json;print('d1_f91_swa15' if json.load(open('$D/metrics/judge.json'))['pass'] else 'v12_f91_swa15')")
$P deploy/vision_worker/tools/make_pack_cp1.py $D $ACT d1_f91_swa15 v12_f91_swa15 --posture=runs_person/_pack_v12w_real/posture.json > $D/metrics/pack_ids.json
cp -r deploy/vision_worker/integration_cp1_1125 $D/code_실시간_vision-rt-1125
cp -r deploy/vision_worker/postflight_1125 $D/postflight_2차 && mkdir -p $D/postflight_2차/weights && cp runs_person/rtd_v12_f91_swa15/weights/best.pt $D/postflight_2차/weights/rtd_v12_f91_swa15.pt
mkdir -p $D/eval_실기체C && cp -r data/test_real_c/images data/test_real_c/labels data/test_real_c/ignore.json data/test_real_c/manifest.json $D/eval_실기체C/
cp metrics/test_real_c_edge_ign_*.csv metrics/test_obl_d1_f91_swa15.csv metrics/test_v2_edge_ign_d1_f91_swa15.csv metrics/test_kr_edge_d1_f91_swa15.csv metrics/test_auair_d1_f91_swa15.csv runs_person/d1_f91/results.csv $D/metrics/ 2>/dev/null
$P - << EOF
import json
j=json.load(open('$D/metrics/judge.json')); act='$ACT'
L=['# 실기체 비전 인계 — 학교 서버 → 데스크톱 (2026-11-25)','',
'기준 = capstone1_project `seonghun` 브랜치 d6d5de7 · 이 폴더 = 그 위에 더할 것 전부 (실기체 REAL 만 · 시뮬 없음)','',
'## 폴더 지도','',
'| 폴더 | 무엇 | 어디에 |','|---|---|---|',
'| `models_REAL/` | 탐지 모델 D1 · v12 (되돌리기) · 자세 계수 · SigLIP 색 `color_siglip2` · 1.4 검증 `verify_v14` · `active.json` | `server/data/models/` 에 그대로 |',
'| `db/` | 승인 MODEL 설정 행 (`add_models.sql` · `config_rows.csv`) | DB |',
'| `code_실시간_vision-rt-1125/` | 1차 실시간 worker 패치 (기하 자세 · SigLIP 색 · DEM 좌표 · 1.3 녹화 · 1.4 그림자 · 엔진 도구) — README · `.patch` · `.bundle` | `git am 0001-*.patch` 또는 `git fetch vision-rt-1125.bundle vision-rt-1125` |',
'| `postflight_2차/` | 비행 뒤 2차 재분석 도구 (여러 시점 자세 · 좌표 자체 보정 · VLM 색 · RT-DETR 합침 · 실비행 평가 · 라벨) | 녹화 비전 worker 쪽 재료 |',
'| `eval_실기체C/` | 학습에 안 쓴 실기체 평가셋 120장 (정답 · 무시 영역) | 인수 검증 · 사람 얼굴 있음 (공유 주의) |',
'| `metrics/` | 판정 · 수치 원본 | |','',
'## 탐지 모델 판정 (D1 = 실기체 데이터 재학습)','',
'## 한눈에','',
f'- **active = `{act}`** ({"D1 이 사전 기준 통과" if j["pass"] else "D1 기준 불통과 → 배포 모델 v12 유지"})',
'- D1 = COCO YOLO11m 부터 v12 와 같은 설정 30 에폭 · 학습 = v12 목록 + 실기체 창 1,366 × 3 (운동장 1차 11-23 · 해질녘 코트 1편) · 에폭 15~29 평균',
'- 실기체 라벨 = 배포 모델 + 추적 + Claude 눈 판정 (사람 검수 전) · 1회 학습 (원래 계획 2회)',
'- 판정 사유: ' + ('통과' if j['pass'] else ' · '.join(j['why'])),'',
'## 수치 (AP50 · 기준 = v12 swa15 3회 평균)','','| 평가셋 | v12 평균 | D1 | 차 %p |','|---|---|---|---|']
L+= [f'| {t} | {b} | {v} | {d} |' for t,b,v,d in j['rows']]
L+=['',f'- 도로 헛탐지 (AU-AIR) D1 = {j["road_fp"]} 건/장 · 실기체 빈 장 헛탐지 = {j["real_empty_fp"]}',
'- 실기체 C = 학습에 안 쓴 영상 (운동장 2차 · 디관앞 2편 · 0.5 fps · 120장 · 사람 191 · 애매 146곳 채점 제외 · 이착륙 근접 장면 제외)','',
'## 제 2 서버 (데스크톱 · RTX 4080 SUPER) 에 넣기','',
'규격 = capstone1_project `seonghun` 브랜치 (d6d5de7) — `vision_ingest.load_detector` · `real_vision_worker.active_detector` 로 실제 불러 봄 (REAL · SIM 통과)','',
'1. DB 에 모델 설정 2개 (REAL) 추가: `psql ... -f db/add_models.sql` (승인 MODEL 행 · 해시 = canonical sha256 · 이미 있으면 건너뜀) — 또는 `db/config_rows.csv` 를 `server/db/install/config.csv` 끝에 붙이고 초기화',
'2. `server/data/models/` ← `models_REAL/` 내용 (active.json 의 UUID 가 1 의 행과 짝 · 시뮬 꾸러미는 안 만듦)',
'3. 처음엔 `VISION_TRT=0` (PyTorch FP16) — TensorRT 엔진은 GPU · TensorRT 판마다 달라 데스크톱 4080 SUPER 에서 직접 빌드 (`app/tools/build_engine.py` · FP16 · imgsz [736,1280] · batch 4) → model.json `engine` · DB `engine_sha256` 갱신 → 인수 검증 test_v2 AP50 ≈ 0.64',
'4. 되돌리기 = 같은 폴더 `active.json` 의 name · model_config_id 를 v12_f91_swa15 행으로 (`metrics/pack_ids.json`)',
'5. 확인: worker 상태 `model` 이름 · 실기체 영상 한 편 다시 돌려 후보 수 비교','',
'## 주의','','- 실기체 라벨은 사람이 검수하지 않았다 · 반복 1회라 반복 폭 (±3.4 %p) 안 차이는 우연일 수 있다',
'- 해질녘 · 밤 영상은 운용 조건 밖 (낮 비행 기준)']
open('$D/README.md','w').write('\n'.join(L)+'\n')
EOF
rclone copy $D "gdrive:실기체_비전_인계_1125" --drive-root-folder-id 1xr_Q10VQhIevq8gUZpY5m-xYMGroGht0 --transfers 4 --stats-one-line && echo "업로드 완료 → 비젼/실기체_비전_인계_1125 (active=$ACT)"
