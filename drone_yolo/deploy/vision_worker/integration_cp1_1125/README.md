# 비전 실시간 1차 추론 — 기하 자세 · SigLIP 상의 색 · 실기체 DEM 좌표 (2026-11-25 · 비전)

> 기준 브랜치 `seonghun` (6ac5f24 · 11-25 07:51 · 실기체 추적 · 미리보기 판) 위 작업 브랜치 `vision-rt-1125`.
> 역할 나눔: **1차 = 실시간** (이 문서 · 프레임마다 · worker 안) / **2차 = 녹화 뒤 재분석** (데스크톱 세션 · 녹화 비전 worker · 여러 시점 · SAM 색).
> 2차는 1차 관측을 읽기만 하므로, 1차는 **기존 필드 이름과 형식은 그대로 두고 필드만 추가**했다.

## 1. 무엇이 들어갔나

| 기능 | 실기체 worker (`real_vision_worker.py`) | 관제 worker (`vision_core/ingest.py`) | 근거 |
|---|---|---|---|
| 기하 자세 판별 | ✅ 관측마다 `posture` = {label, p (lying · sitting · standing), fit, method `phys-geom-v1`} | — (기존 박스 2특징 상태 추적 그대로) | UE 누움 vs 서기 AUROC 0.82 → 0.95 · 연구 코드와 로그 가능도 차 < 1e-13 |
| 상의 색 SigLIP 2 | ✅ `upper_color` (같은 12색) + `upper_color_p` · `color_method` | ✅ 판정기만 교체 (누적 · 조건 비교 그대로) | 색 균형 1순위 규칙 → SigLIP: UAV-Human 0.29 → 0.51 · PETA 0.27 → 0.56 · 디관 영상 0.42 → 0.89 |
| DEM 좌표 | ✅ `GeoResolver` 의 terrain 갈고리에 DEM (평지 코드 그대로) · 근거 `geo.reason` = `DEM_GROUND` | (이미 있음 · `VISION_DEM_DIR`) | UE G1 평지 가정 P95 41.8 m |
| 1.3 실비행 녹화 | — | ✅ `record.py` (REAL 배포판 그대로) | `VISION_RECORD_DIR` 일 때만 |
| 1.4 2차 검증 그림자 | — | ✅ `verify.py` · `_rtmlib_vitpose.py` (REAL 배포판 그대로) | `VISION_VERIFY=shadow` 일 때만 · 관제 수치 안 바뀜 |

## 2. 파일

| 파일 | 변경 |
|---|---|
| `server/app/vision_core/rt_posture.py` · `rt_color.py` · `rt_geo.py` | **새 파일** |
| `server/app/vision_core/record.py` · `verify.py` · `_rtmlib_vitpose.py` | **새 파일** (학교 서버 drone-real 배포판 11-14 과 바이트 같음) |
| `server/app/real_vision_worker.py` | `active_detector` (FIELD_TRT 엔진 선택) · `location` (DEM 갈고리) · `posture` (새 함수) · `frame_observations` (색 · 자세 · 필드 추가) · `main` (판정기 · DEM 준비) — 상류 추적 · 미리보기 그대로 |
| `server/app/real_vision_api.py` | `Posture` 새 DTO · `Person` 에 선택 필드 3개 (`upper_color_p` · `color_method` · `posture` · 기본 None) — 옛 worker 의 보고도 그대로 통과 |
| `server/app/vision_core/ingest.py` | 색 판정기 한 줄 · 녹화 · 검증 갈고리 6줄 |
| `server/app/tools/build_engine.py` · `verify_detector.py` | **새 파일** (엔진 빌드 · 인수 검증 · 비전 worker 1.2 도구) |
| `color.py` · `state.py` · `pose.py` · `geo.py` · `detector.py` | **안 건드림** |

## 3. 환경 변수 (기본값 = 켜짐 · 꾸러미 없으면 지금 동작으로 계속)

| 변수 | 기본 | 뜻 |
|---|---|---|
| `VISION_COLOR` | `auto` | `auto` 꾸러미 있으면 SigLIP · 실패하면 규칙 / `siglip` 실패하면 오류 / `rule` 규칙 |
| `VISION_COLOR_PACK` | `$INGEST_MODEL_DIR/color_siglip2` | 186 MB · 해시 선검사 · GPU +0.4 GB |
| `FIELD_POSTURE` | `1` | `0` 이면 실기체 자세 끔 |
| `VISION_DEM_DIR` · `VISION_DEM_FILE` | 없음 | 실기체 worker 에도 주면 DEM (캠퍼스 = `server/data/spatial/campus-04e1b46514574d45/terrain`) |
| `FIELD_HOME_LAT` · `FIELD_HOME_LON` | 없음 | 이륙점 (고도 기준) · 없으면 기체 바로 아래를 기준으로 (`HOME_UNKNOWN`) |
| `FIELD_GEO_DEM` | `1` | `0` 이면 DEM 끔 (평지) |
| `VISION_RECORD_DIR` · `VISION_VERIFY` | 없음 | 관제 worker 녹화 · 2차 검증 그림자 |
| `FIELD_TRT` | `0` | `1` 이면 model.json `engine` (이 GPU 에서 만든 엔진 · 해시 검사) 로 TensorRT · 해시 틀리면 기동 거부 |

- 모델 폴더: 드라이브 「비젼/모델_D1_실기체_1125/models_REAL」 에 `color_siglip2/` · `verify_v14/` 를 같이 넣었다 (실기체만 · SIM 꾸러미 없음)

## 3-1. TensorRT (데스크톱 RTX 4080 SUPER)

- 엔진은 GPU · TensorRT 판마다 따로 만들어야 한다 — 학교 서버 3090 엔진은 못 씀. 양자화는 **FP16** (INT8 은 보정 데이터 · 정확도 재검증이 필요해 안 함)
- 순서: ① `python -m app.tools.build_engine --weights data/models/<모델>/best.pt` (FP16 · [736,1280] · batch 4 · 수 분)
  ② `python -m app.tools.verify_detector --data <test_v2> --weights … --engine <엔진> --expect 0.64` (.pt 와 AP50 ±0.003)
  ③ model.json 에 `engine {file, sha256}` · DB 행 payload `engine_sha256` · `runtime_backend tensorrt` 로 새 행 (content_hash 다시 계산) ④ `FIELD_TRT=1`
- 그전까지 `FIELD_TRT=0` (PyTorch FP16) — 3090 에서 한 장 ≈ 40 ms (5 FPS 기준 충족) · 4080 SUPER 도 비슷하거나 빠름
- 1.4 그림자 검증의 ViTPose 엔진은 첫 기동 때 자동으로 만든다 (`VISION_VERIFY_DIR/_engine` · 1~2분)

## 3-2. 자세 — 1차 · 2차 역할

- 1차 (여기): **한 장** 기하 자세 확률만 관측에 붙임 · 등급을 바꾸지 않음
- 2차 (녹화 뒤): 같은 사람의 여러 장을 **한 가설로 묶어** 다시 판정 — 키 · 몸 방위가 관측 내내 같다는 묶음 가설 J + 박스 위 · 아래 변으로 키 회귀 R (연구 코드 `drone_yolo/phys_multiview_probe.py` · UE 비행 5초 누움 AUROC 0.91 → 0.98 · 앉음 vs 서기 0.999) · 시선 방향 누움 (한 장으로는 서기와 같은 박스) 은 여기서만 풀린다
- 2차는 1차 `posture.p` 를 장마다 가능도로 다시 써도 되고, 박스 · pose 로 처음부터 다시 계산해도 된다

## 4. 시험 (학교 서버 · RTX 3090 · 11-25 새벽)

- 실기체 worker 전 경로 (탐지 → 색 → 자세 → DEM 좌표) — 11-23 운동장 실비행 프레임 · 가짜 pose (18 m · 짐벌 −45°): 서 있는 사람 `standing 0.96` · 누운 사람 `lying 0.999` · 색 `siglip2-zs` · 좌표 `DEM_GROUND` (평지 대비 위치 차 1.5~7 m (위도 방향))
- `Completion` DTO (extra=forbid) — 새 필드 · 옛 형식 둘 다 통과
- 관제 worker `observe()` — SigLIP 색 · 조건 비교 · 상태 · 녹화 갈고리 정상
- 로더: `real_vision_worker.active_detector` · `vision_ingest.load_detector` (REAL · SIM) — 꾸러미 통과
- 1.4 그림자 검증 — 엔진 자동 빌드 → 판정 18건 · VLM 요청 파일 (11-25 08:5x 재시험)
- 상류 추적 (FieldTracks · candidate_id) + 미리보기 (preview) + 새 필드를 한 Completion 으로 — 통과
- ⚠ 안 한 것: 실제 백엔드 · 컨테이너 안 시험 (fastapi 없는 환경 · 상류 tests/real_vision_contract.py 는 옛 형식만 보내 새 필드 기본값 None 으로 통과하는 구조) · 실비행 판정

## 5. 병합 · 충돌 메모 (데스크톱 2차 추론과)

- 2차 쪽 이름 (`phys_posture.py` · `seg_color.py` · `real_pose.py` · `real_recording.py`) 은 쓰지 않았다
- 겹칠 수 있는 곳 = `real_vision_worker.py` · `real_vision_api.py` · `ingest.py` — 둘 다 고쳤다면 **이 브랜치는 위 줄만 바꿨으니** 2차 쪽 변경 위에 다시 얹으면 된다 (`git diff seonghun..vision-rt-1125`)
- 2차가 1차 관측의 `upper_color` · `geo` 를 읽으면 그대로 · 새 `posture` · `upper_color_p` 는 2차의 여러 시점 판정 사전값으로 쓸 수 있다
- ⚠ 실비행 프레임에서 빨간 트랙 위 사람의 색이 `pink` 로 많이 나옴 (배경 번짐) — 2차 SAM 분할 색이 이걸 고치는 몫
