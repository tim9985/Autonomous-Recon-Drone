# 금요일 (11-27) 서버 반영 — 실기체 좌표 DEM 기본 · 탐지 2차 확인 그림자

기준 = `seonghun` **8375c94** (Integrate real vision handoff …) · 커밋 2개 · `git am 0001-*.patch 0002-*.patch` (원격 새로 받아 적용 · 컴파일 확인)

## 아침에 할 일 (10분)

1. 드라이브 `서버반영_1127/` 통째로 관제 서버에 받기 (models 포함 6 GB)
2. `bash 서버반영_1127/apply.sh <저장소 경로>` — seonghun 최신 받기 · 패치 2개 커밋 · 2차 확인 모델 복사 (git 제외) · 컴파일 확인 (11-26 최신 seonghun 8375c94 에 시험 통과)
3. `docker compose build` (vision 이미지) → `field-vision` 재시작 → 아래 「반영 뒤 확인」 첫 로그
4. 이상 없으면 `git push` (스크립트는 push 안 함) · 2차 확인은 기본 꺼짐 — 켜려면 `.env` 에 `FIELD_DET_VERIFY=shadow`

- 탐지 모델은 그대로 `v12_f91_swa15` (11-27 새 학습 판정 전 · 바뀌면 따로 알림)

| 패치 | 내용 |
|---|---|
| 0001 | 실기체 좌표 DEM 기본 · DEM 못 쓰면 평지 (아래 1절) |
| 0002 | 탐지 2차 확인 **그림자 모드** (GDINO + OWLv2 + Qwen3-VL-2B · 파일만 · 기본 끔) — 비교표 `탐지_2차확인_모델비교.md` · 모델 `models/det_verify/` (6.1 GB) |

## 0002 탐지 2차 확인 그림자 — 넣는 법

1. 모델: `models/det_verify/` (gdino · owlv2 · qwen3vl2b · HF 오프라인 형식) → 운용 `server/data/models/det_verify/`
2. 이미지: `images/vision/Dockerfile` 에 `transformers==5.17.0` 한 줄 추가됨 → vision 이미지 다시 빌드 (안 하면 그림자만 꺼지고 탐지는 그대로)
3. 켜기: `.env` 에 `FIELD_DET_VERIFY=shadow` → `field-vision` 재시작 · 로그 `det_verify shadow ready`
4. 결과: `/scratch/det_verify/<run>/det_verify.jsonl` — 후보마다 2초에 한 번 `scores {gdino, owlv2, qwen}` · `score` · `rank_hint keep|demote` (문턱 0.135)
5. 관제 화면 · 후보 · 기록은 **바뀌지 않음** · GPU +7.4 GB (4080 SUPER 16 GB 중 상시 4.8 GB → 여유 ≈ 3.8 GB) · 대기열 넘치면 버림 (실시간 안 막음)
- ⚠ 시험 환경 = transformers 5.17 · torch 2.13 (학교 서버) — 이미지의 torch 2.8 과는 안 맞춰 봄 · 첫 기동 로그로 확인

## 0001 좌표

## 바뀌는 것

| 파일 | 내용 |
|---|---|
| `server/compose.yaml` | `field-vision` 에 `VISION_DEM_DIR: /dem` — `environment:` 를 통째로 다시 써서 공통 설정의 DEM 이 빠져 있었음 (지금 운용은 **평지로 계산 중**) |
| `server/app/vision_core/rt_geo.py` | `VISION_DEM_DIR` 없으면 `/dem` 기본 |
| `server/app/real_vision_worker.py` | `location` — DEM 먼저 · 못 쓰면 평지로 계산 (전에는 좌표 보류) |

## 좌표 근거 (`geo.reason`)

| 경우 | reason |
|---|---|
| DEM 안 · 비행 보고 이륙점 있음 (정상) | `DEM_GROUND` |
| DEM 안 · 이륙점 모름 (기체 바로 아래를 기준) | `DEM_GROUND · HOME_UNKNOWN` |
| 캠퍼스 DEM 밖 · 값 없음 | `LOCAL_GROUND_PLANE · DEM_NO_DATA` (`…_AT_REFERENCE`) |
| 광선이 DEM 과 안 만남 | `LOCAL_GROUND_PLANE · DEM_NO_HIT` |
| DEM 폴더 없음 · 열기 실패 | `LOCAL_GROUND_PLANE · DEM_UNAVAILABLE` |

- 시험 (학교 서버 · 브랜치 코드 그대로): 위 4가지 모두 의도대로 · 컴파일 정상
- 기울기 · 자세 변화 · 거리 초과 · 발끝 잘림 같은 사유는 지금처럼 `PENDING`

## 반영 뒤 확인

- `field-vision` 로그 첫 줄: `Field color siglip2-zs; ground TERRARIUM /dem; posture phys-geom-v1`
  - `ground flat AGL` 이면 DEM 마운트 · 환경변수 확인 · `color rule-v0` 이면 `/models/color_siglip2` 없음 (드라이브 `실기체_비전_인계_1125/models_REAL/` 복사)
- 탐지 모델 = `v12_f91_swa15` (드라이브 `models_REAL` · `db/add_models.sql`) — git 의 `active.json` 은 아직 옛 `v12_f91_swa`
- `FIELD_CAMERA_HFOV_DEG` = 렌즈 실측값 (비어 있으면 대각 62° 가정 → 좌표 · 자세 같이 틀어짐)
