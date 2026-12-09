"""
fair_add_ours.py — 공정 비교 (fair_eval.py) 에 우리 모델 하나만 더 넣기 (12-01 · 배포 v12_f91_swa15 로 표 다시)
  fair_eval 과 같은 사진 (gt.npz 이름 순서) · 같은 Model (운용 4조각 · imgsz 1280 · 확신 ≥ 0.01 · NMS 0.6 · FP16)
  저장 runs_fair/<셋>/<모델>@tile1280.npz → fair_metrics.py 가 그대로 읽음
실행  python fair_add_ours.py v12_f91_swa15
"""
import sys, time
import cv2, numpy as np
from bench_all import BASE, Model
from fair_eval import OUT, SETS

m = sys.argv[1]; mdl = Model(BASE / "runs_person" / m / "weights" / "best.pt", 1280)
for s in SETS:
    d = OUT / s; out = d / f"{m}@tile1280.npz"
    if out.exists() or not (d / "gt.npz").exists():
        continue
    names = np.load(d / "gt.npz")["names"]; ii, bb, cc = [], [], []; t0 = time.time()
    for i, n in enumerate(names):
        img = cv2.imread(str(BASE / "data" / s / "images" / str(n))); b, c = mdl(img)
        ii.append(np.full(len(c), i, np.int32)); bb.append(np.asarray(b, np.float32).reshape(-1, 4)); cc.append(np.asarray(c, np.float32))
    np.savez_compressed(out, img=np.concatenate(ii), box=np.concatenate(bb), conf=np.concatenate(cc)); print(s, len(names), f"{time.time()-t0:.0f}s", flush=True)
