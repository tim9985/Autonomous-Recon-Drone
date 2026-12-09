# 자율 정찰 드론 관제 시스템 (RECON DRONE)

> 실종자 수색용 자율 정찰 드론 — **안 본 곳부터** 자동 경로로 날고, AI 가 찾은 **사람 후보 (위치 · 자세 · 상의 색)** 를 관제사가 최종 확인한다

금오공과대학교 소프트웨어공학과 캡스톤디자인 2026 (09 ~ 12) · 🏅 **kit Engineering Fair 2026 캡스톤디자인 동상**

- 이시원 — 경로 알고리즘 · 의미구역 분할 · 관제 웹
- 서성훈 — 관제 서버 · 기체 조립 · 게이트웨이 (RPi) · 실비행
- **정서인 — 비전** (사람 탐지 모델 · 자세 · 상의 색 · 위치 좌표 · 성능 평가) → 이 저장소 `drone_yolo/` · `obsidian/`

![시스템 운용도](docs/portfolio/system_architecture.png)

## 결과 — 최종발표 자료 v1.0 (12-05) 기준

| 요구 | 결과 | 기준 | 잰 곳 |
|---|---|---|---|
| V01 추론 시간 | **약 25 ms** | ≤ 30 ms | 중앙서버 RTX 4080 SUPER · 4조각 중앙값 |
| V02 처리율 | **약 40 FPS** | ≥ 5 FPS | 〃 |
| V03 탐지 정확도 | **AP50 0.909** | ≥ 0.80 | 실비행 선별 구간 (참고) |
| V04 좌표 정확도 | **P95 ≤ 4.3 m** | 10 ~ 15 m | 시뮬레이션 |
| V05 신뢰도 문턱 | **0.20** | F2 로 선정 | 재현율 중시 · 헛탐지 ≤ 1 건/장 |
| V06 프레임 오탐 | **0.79 건/장** | ≤ 1 건/장 | 실비행 |
| I01 관측 완료도 | **95.26 %** | ≥ 90 % | 시뮬레이션 · S자 경로 대비 +33 ~ 41 %p |

## 비전 파트

```mermaid
flowchart LR
  A["드론 영상<br/>1920×1080"] --> B["4조각<br/>1280×720"] --> C["YOLO11m 탐지<br/>문턱 0.20"] --> D["박스 합치기"] --> E["BoT-SORT 추적"] --> F["자세 · 상의 색 · 위치"] --> G["사람 후보 카드<br/>관제 웹 지도"]
```

| 무엇 | 결과 |
|---|---|
| 사람 탐지 — 학습에 안 쓴 장소 3곳 | AP50 한국 산악 1.000 · 숲 (WiSARD) 0.663 · 비스듬 (Okutama) 0.627 |
| 공개 · 최신 모델 18종과 같은 채점 | 처음 보는 3곳 평균 AP50 **0.687** — 2위 AeroNova 0.640 · Grounding DINO 0.611 · 출발점 COCO YOLO11m 0.524 |
| 자세 AUROC | 누움 0.97 · 서기 0.81 · 앉음 0.76 |
| 상의 색 12종 | SigLIP 2 제로샷 · macro F1 0.32 ~ 0.71 (평가셋 6개) |

<img src="drone_yolo/deploy/AP곡선_3종_슬라이드용.png" width="520" alt="PR 곡선">

- **데이터가 구조보다 컸다** — 드론 공개 데이터 10종을 원본부터 다시 구성 (v12 · 18,601장 · 사람 박스 10만) · 확대 금지 · 장면 중복 상한 · 라벨 구멍 가림
- 학습 — COCO YOLO11m · imgsz 1280 · 30 에폭 · 에폭 15~29 가중치 평균 (SWA) → [조건 정리](<drone_yolo/deploy/탐지모델_파인튜닝_조건_v12_f91_swa15.md>)
- 해 봤지만 버린 것 — 모델 키우기 · RT-DETR 교체 · NWD 손실 · 현장 BN 맞추기 · 2차 확인기 … 판정 기준을 미리 적고 짝 부트스트랩 95 % 구간으로 판정 → [실험 색인](<obsidian/04 실험/_실험 색인.md>)
- 배포 — 실시간 vision worker (Docker · TensorRT FP16 · RTSP) → [`drone_yolo/deploy/vision_worker/`](drone_yolo/deploy/vision_worker/README.md)

## 저장소 지도

| 폴더 | 내용 |
|---|---|
| [`drone_yolo/`](drone_yolo/) | 비전 코드 — 데이터 구성 · 학습 · 평가 · 공정 비교 · 강건성 · 자세 · 상의 색 · 좌표 · vision worker · 수치 원본 `metrics/` |
| [`obsidian/`](obsidian/) | 비전 지식 볼트 — 실험 · 결정 · 계획 · 기록 (폴더 지도 `obsidian/09 기록/문서와 코드 위치.md`) |
| [`server/`](server/README.md) | 중앙서버 틀 — sandbox 실행본 · 로컬 PC 이전 · 실지도 게이트웨이 (비밀 · DB · 미디어 제외) |
| [`보고서/`](보고서/) | 팀 문서 (md) — 비전 문서 · 설계 검토 · ERD · 예산 |
| [`migration/`](migration/) · [`MIGRATION.md`](MIGRATION.md) | 학교 서버 → 로컬 PC 이전 (11-19) |

**저장소 밖 (비공개 Google Drive)** — 최종발표 · 보고서 · 시연 영상 · 학습 데이터 v12 (정답 레이블 포함) · 최종 모델. 데이터셋 약관 · 개인정보 때문에 공개하지 않는다.

## 기술

- 비전 — PyTorch · Ultralytics YOLO11 · TensorRT · ONNX · SigLIP 2 · ViTPose · BoT-SORT · OpenCV · FiftyOne
- 시스템 — Docker Compose · FastAPI · PostgreSQL/PostGIS · React PWA · ArduPilot · MAVLink · Tailscale · UE 5.5 + Cosys-AirSim

## 이력

- 2026-12-09 — 학교 서버 반납 · 포트폴리오 정리
- 2026-11-19 — 학교 서버 → 로컬 PC 이전 · `tim9985/Capstone` 에서 이 저장소로 (이력 375 커밋)
- 2026-09-14 — 옛 `drone_yolo` 저장소를 `drone_yolo/` 로 이력째 합침
