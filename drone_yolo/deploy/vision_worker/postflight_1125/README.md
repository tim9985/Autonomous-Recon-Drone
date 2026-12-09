# 비행 뒤 2차 재분석 도구 — 학교 서버 비전에서 넘김 (2026-11-25)

> 1차 (실시간 worker) 는 `code_실시간_vision-rt-1125` 패치. 여기는 **녹화를 다시 보는 2차** 쪽 도구 · 모델 — 데스크톱 녹화 비전 worker 에 붙일 재료.
> 전부 연구 스크립트 (drone_yolo 폴더 구조 가정 · `BASE/data` · `BASE/runs_person`) — 실시간 경로에 그대로 넣지 말 것.

## 무엇이 있나

| 임무 | 파일 | 하는 일 | 근거 수치 (UE · 공개셋) | 상태 |
|---|---|---|---|---|
| **자세 여러 시점 재판정** | `phys_multiview_probe.py` (`hyp_ll` · `joint_scores`) · `phys_multiview_flight.py` · `phys_posture_probe.py` · `phys_flight_eval.py` | 같은 사람의 여러 장을 한 가설로 묶음 (키 · 폭 · 세계 몸 방위 고정 = J) + 박스 위 · 아래 변으로 키 회귀 (R) | UE 비행 5초 누움 AUROC 한 장 0.910 → **J 0.982** · 앉음 vs 서기 (키 회귀) 0.999 · 잡음 (짐벌 +2° · 고도 ×1.1 · 박스 ±12 %) 5초 0.972 | 진단 · 실비행 판정 「11-15 V15」 전 |
| **좌표 자체 보정** | `geo_selfcal.py` (`--selftest` UE) · `geo_selfcal_probe.py` | 녹화의 탐지 + pose 만으로 짐벌 피치 · 방위 치우침 · 시각 어긋남 추정 → 좌표 다시 계산 | UE 좌표 오차 중앙 3.6 → 1.5 m | 도구 · 실비행 판정 전 |
| **상의 색 VLM 확인** | `vlm_color_sidecar.py` | Qwen3-VL-4B 가 크롭 + 질의 파일을 읽어 색 판정 (1.4 그림자 검증의 `vlm_req.jsonl` 을 읽음) | 색 균형 1순위 SigLIP 대비 UAV-Human +0.13~0.27 · UE +0.15~0.26 · NOMAD +0.08~0.21 · 64 ms · GPU 8.3 GB | 그림자 · 실비행 판정 전 |
| **탐지 합침 재분석** | `weights/rtd_v12_f91_swa15.pt` (RT-DETR-L) · `ens_rtd_eval.py` | v12 + RT-DETR 박스 합침 (WBF) 으로 놓친 사람 다시 찾기 | 합침 숲 +3.3 · 비스듬 +9.4 %p · 누움 0.667 → 0.751 · ⚠ 단독은 도로 헛 38 건/장 → **합침 전용** · 실시간 ❌ (89 ms) | 재분석 전용 |
| 실비행 평가 | `real_flight_eval.py` | 녹화 → 배포 worker 다시 돌림 → 헛탐지 · AP50 · 출연자별 색 · 등급 · 좌표 오차 (`--gt gt.json`) · 라벨 내보내기 | | ⚠ 경로 상수 3개 (`SANDBOX` · `V13` · `DEM`) 가 학교 서버 경로 → 브랜치 `server/` · DEM 타일 경로로 바꿔 씀 |
| 실기체 라벨 | `label_draft.py` · `real1124_*.py` | 모델 초안 → 추적 보간 → 크롭 시트 눈 판정 → 누운 사람 박스 몸 전체 보정 → 평가셋 | 11-24 운동장 · 디관앞 라벨에 씀 | 도구 |
| 카메라 보정 | `camera_calib.py` | 체커보드 → 화각 · 왜곡 → `FIELD_CAMERA_HFOV_DEG` | | **아직 측정 안 함** (지금 렌즈 확정 필요) |

- 의존 모듈 (같이 넣음): `eval_test_v2.py` · `analyze_dets.py` · `diag_headroom.py` · `tile_merge.py` · `ignore_regions.py` · `color_lab.py` · `eval_color.py` · `make_present_dd.py` · `make_posture_crops.py`
- 환경: python 3.10 · ultralytics 8.4.102 · torch · scipy (VLM 은 transformers 별도 환경)

## 1차 ↔ 2차 연결

- 1차 관측 (실기체 worker) 에 `posture` (한 장 기하 자세 확률) · `upper_color_p` · `color_method` 가 붙는다 → 2차 여러 시점 판정의 장마다 입력으로 바로 씀
- 1차는 등급을 바꾸지 않는다 — 누움 최종 판정 · 색 최종 판정은 2차 (여러 장 · SAM 색 · VLM) 몫
