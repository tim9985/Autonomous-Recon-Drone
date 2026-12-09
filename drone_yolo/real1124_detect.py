"""
real1124_detect.py — 11-24 실비행 영상 (드라이브 실비행.zip) 라벨 초안용 탐지 덤프 (D1 · 11-24 밤)

  입력  data/real_flight/1124/<영상>/frames5/*.jpg (5 fps · 1920×1080)
  탐지  배포 모델 v12_f91_swa15 · 운용과 같은 타일 4장 1280×720 · conf ≥ 0.05 · NMS 0.6 + 경계 합치기 (eval_test_v2 와 같은 순서)
  추적  BoT-SORT (configs/trackers/botsort_t015.yaml 값 · ReID 없음 · 카메라 움직임 보정 sparseOptFlow) — 5 fps 연속 프레임
  출력  data/real_flight/1124/<영상>/dets5.json  {프레임: [[x1,y1,x2,y2,conf,track_id], ...]}  (track_id -1 = 추적 안 붙음)
실행  python real1124_detect.py <영상 id> [...]
"""
import json, sys
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent
W8 = BASE / "runs_person" / "v12_f91_swa15" / "weights" / "best.pt"
ROOT = BASE / "data" / "real_flight" / __import__("os").environ.get("REAL_DAY", "1124")   # 11-27: REAL_DAY=1127 로 다른 비행 날


def main(vids):
    from types import SimpleNamespace
    from ultralytics import YOLO
    from ultralytics.trackers.bot_sort import BOTSORT
    from tile_merge import edge_merge, TILES, TW, TH
    model = YOLO(str(W8))
    targs = SimpleNamespace(tracker_type="botsort", track_high_thresh=0.15, track_low_thresh=0.1, new_track_thresh=0.15,
                            track_buffer=30, match_thresh=0.8, fuse_score=True, gmc_method="sparseOptFlow",
                            proximity_thresh=0.5, appearance_thresh=0.8, with_reid=False, model="auto")
    for v in vids:
        D = ROOT / v; ims = sorted((D / "frames5").glob("*.jpg")); out = {}
        tr = BOTSORT(targs)
        for k, p in enumerate(ims):
            img = cv2.imread(str(p)); ih, iw = img.shape[:2]
            tiles = [img[y:y + TH, x:x + TW] for x, y in TILES]
            res = model.predict(tiles, imgsz=1280, conf=0.05, batch=4, half=True, verbose=False)
            box, cf, tl = [], [], []
            for t, ((ox, oy), r) in enumerate(zip(TILES, res)):
                b = r.boxes
                if len(b):
                    box.append(b.xyxy.cpu().numpy() + np.array([ox, oy, ox, oy], np.float32)); cf.append(b.conf.cpu().numpy()); tl.append(np.full(len(b), t))
            if box:
                box = np.concatenate(box); cf = np.concatenate(cf); tl = np.concatenate(tl)
                keep = cv2.dnn.NMSBoxes([[float(a), float(b_), float(c - a), float(d - b_)] for a, b_, c, d in box], cf.tolist(), 0.05, 0.6)
                keep = np.array(keep).ravel().astype(int) if len(keep) else np.array([], int)
                box, cf, tl = box[keep], cf[keep], tl[keep]
                box, cf = edge_merge(box, cf, tl, iw, ih)
            else:
                box, cf = np.zeros((0, 4), np.float32), np.zeros(0, np.float32)
            # 추적 — BOTSORT.update 는 results 꼴 (xywh · conf · cls) 을 받는다
            xywh = np.stack([(box[:, 0] + box[:, 2]) / 2, (box[:, 1] + box[:, 3]) / 2, box[:, 2] - box[:, 0], box[:, 3] - box[:, 1]], 1) if len(box) else np.zeros((0, 4), np.float32)
            tid = np.full(len(box), -1)
            try:
                tracks = tr.update(_Res(xywh, box, cf), img)
                # tracks: [x1,y1,x2,y2,id,score,cls,idx]
                for t in tracks:
                    idx = int(t[-1])
                    if 0 <= idx < len(tid):
                        tid[idx] = int(t[4])
            except Exception as e:  # 추적 실패해도 탐지는 남긴다
                if k == 0:
                    print("추적 경고:", e)
            out[p.stem] = [[round(float(a), 1), round(float(b_), 1), round(float(c), 1), round(float(d), 1), round(float(s), 4), int(i)] for (a, b_, c, d), s, i in zip(box, cf, tid)]
        json.dump(out, open(D / "dets5.json", "w"))
        n = sum(len(x) for x in out.values()); n20 = sum(sum(1 for b in x if b[4] >= 0.2) for x in out.values())
        print(f"{v}: 프레임 {len(ims)} · 박스 {n} (≥0.20 {n20})", flush=True)


class _Res:
    """BOTSORT.update 가 받는 results 꼴 흉내 (ultralytics 8.4 · conf · xywh · cls · 인덱싱)"""
    def __init__(self, xywh, xyxy, conf):
        self.xywh = np.asarray(xywh, np.float32); self.xyxy = np.asarray(xyxy, np.float32); self.conf = np.asarray(conf, np.float32); self.cls = np.zeros(len(self.conf), np.float32)

    def __len__(self):
        return len(self.conf)

    def __getitem__(self, i):
        return _Res(self.xywh[i].reshape(-1, 4), self.xyxy[i].reshape(-1, 4), np.atleast_1d(self.conf[i]))


if __name__ == "__main__":
    main(sys.argv[1:])
