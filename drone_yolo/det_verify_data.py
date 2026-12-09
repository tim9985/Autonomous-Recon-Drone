"""
det_verify_data.py — 11-25 F 탐지 2차 확인 평가 데이터: 배포 v12_f91_swa15 박스 (확신 ≥ 0.20) → 사람 / 사람 아님 / 애매 + 둘레 크롭

  사람   = 정답과 IoU ≥ 0.3 또는 박스 중심이 정답 안 (박스 습관 차이는 상관없음 — 「사람인가」 만 봄)
  아님   = 어느 정답과도 IoU < 0.1 이고 중심이 정답 밖 · 무시 영역 밖
  애매   = 그 사이 (버림)
  크롭   = 박스 2.5 배 둘레 (최소 112 px) · 원본 해상도 · 셋마다 최대 N 장 (재현율 셋은 앞에서 고르게)
  출력   data/raw/det_verify/<셋>.pkl  [{"crop", "box_in_crop", "conf", "label" (1 사람 · 0 아님), "img", "h"}]
실행  /home/se/miniconda3/envs/drone/bin/python det_verify_data.py
"""
import json, pickle, sys
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent; sys.path.insert(0, str(BASE))
from tile_merge import edge_merge, TILES, TW, TH  # noqa: E402

OUT = BASE.parent / "data" / "raw" / "det_verify"; OUT.mkdir(parents=True, exist_ok=True)
W8 = BASE / "runs_person" / "v12_f91_swa15" / "weights" / "best.pt"
D = BASE / "data"
SETS = {   # 이름: (이미지 폴더, 라벨 폴더, 무시 json, 최대 장수)
    "A": (D / "real_flight/1124/984e309a/labeled/images", D / "real_flight/1124/984e309a/labeled/labels", None, 530),
    "C": (D / "test_real_c/images", D / "test_real_c/labels", D / "test_real_c/ignore.json", 999),
    "SAR": (D / "test_sar/images", D / "test_sar/labels", None, 400),
    "AUAIR": (D / "test_auair/images", D / "test_auair/labels", None, 400),
    "OBL": (D / "test_obl/images", D / "test_obl/labels", None, 400),
    "V2": (D / "test_v2/images", D / "test_v2/labels", D / "test_v2/ignore_v1.json", 400),
    "KR": (D / "test_kr/images", D / "test_kr/labels", None, 300),
}


def iou(a, B):
    if not len(B):
        return np.zeros(0)
    x1 = np.maximum(a[0], B[:, 0]); y1 = np.maximum(a[1], B[:, 1]); x2 = np.minimum(a[2], B[:, 2]); y2 = np.minimum(a[3], B[:, 3])
    i = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (B[:, 2] - B[:, 0]) * (B[:, 3] - B[:, 1]) - i + 1e-9)


def detect(model, img):
    ih, iw = img.shape[:2]
    if (iw, ih) == (1920, 1080):
        tiles = [img[y:y + TH, x:x + TW] for x, y in TILES]
        res = model.predict(tiles, imgsz=1280, conf=0.2, batch=4, half=True, verbose=False)
        b, c, t = [], [], []
        for k, ((ox, oy), r) in enumerate(zip(TILES, res)):
            if len(r.boxes):
                b.append(r.boxes.xyxy.cpu().numpy() + np.array([ox, oy, ox, oy])); c.append(r.boxes.conf.cpu().numpy()); t.append(np.full(len(r.boxes), k))
        if not b:
            return np.zeros((0, 4)), np.zeros(0)
        b, c, t = np.concatenate(b), np.concatenate(c), np.concatenate(t)
        keep = cv2.dnn.NMSBoxes([[float(a), float(q), float(e - a), float(f - q)] for a, q, e, f in b], c.tolist(), 0.2, 0.6)
        keep = np.array(keep).ravel().astype(int); return edge_merge(b[keep], c[keep], t[keep], iw, ih)
    r = model.predict(img, imgsz=1280, conf=0.2, half=True, verbose=False)[0]
    return r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()


def main():
    from ultralytics import YOLO
    model = YOLO(str(W8)); stats = {}
    for name, (idir, ldir, ign, nmax) in SETS.items():
        ims = sorted(idir.glob("*.jpg")); step = max(1, len(ims) // nmax); ims = ims[::step][:nmax]
        ig = json.load(open(ign)) if ign else {}; igb = ig.get("boxes", {}); roi = ig.get("roi", {})
        out = []; n_gt = 0
        for p in ims:
            img = cv2.imread(str(p)); H, W = img.shape[:2]
            gt = []
            lp = ldir / f"{p.stem}.txt"
            if lp.exists():
                for l in lp.read_text().split("\n"):
                    v = l.split()
                    if len(v) >= 5:
                        cx, cy, w, h = (float(z) for z in v[1:5]); gt.append([W * (cx - w / 2), H * (cy - h / 2), W * (cx + w / 2), H * (cy + h / 2)])
            gt = np.array(gt).reshape(-1, 4); n_gt += len(gt)
            ignb = np.array(igb.get(p.stem, [])).reshape(-1, 4)
            r = roi.get(p.stem.rsplit("_", 1)[0])
            boxes, confs = detect(model, img)
            for b, c in zip(boxes, confs):
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                if r is not None and not (r[0] <= cx <= r[2] and r[1] <= cy <= r[3]):
                    continue
                o = iou(b, gt); inside = bool(len(gt) and ((gt[:, 0] <= cx) & (cx <= gt[:, 2]) & (gt[:, 1] <= cy) & (cy <= gt[:, 3])).any())
                if (len(o) and o.max() >= 0.3) or inside:
                    lab = 1
                elif (not len(o) or o.max() < 0.1) and not (len(ignb) and iou(b, ignb).max() > 0.1):
                    lab = 0
                else:
                    continue
                bw, bh = b[2] - b[0], b[3] - b[1]; s = max(2.5 * max(bw, bh), 112)
                X1, Y1 = int(max(0, cx - s / 2)), int(max(0, cy - s / 2)); X2, Y2 = int(min(W, cx + s / 2)), int(min(H, cy + s / 2))
                out.append({"crop": img[Y1:Y2, X1:X2].copy(), "box_in_crop": (b[0] - X1, b[1] - Y1, b[2] - X1, b[3] - Y1), "conf": float(c),
                            "label": lab, "img": p.stem, "h": float(bh)})
        pickle.dump(out, open(OUT / f"{name}.pkl", "wb"))
        stats[name] = {"장": len(ims), "정답 사람": n_gt, "박스": len(out), "사람": sum(o["label"] for o in out), "아님": sum(1 - o["label"] for o in out)}
        print(name, stats[name], flush=True)
    json.dump(stats, open(OUT / "stats.json", "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
