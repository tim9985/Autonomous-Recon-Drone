"""
c_union.py — 실기체 C 정답 보강 (11-25 H 판정 전 · 모든 모델 같게)

  왜  C 정답은 v12 · GDINO 후보를 눈으로 판정해 만듦 → v12 가 못 찾고 새 모델만 찾은 사람은 정답에 없어 헛탐지로 셈 (새 모델에 불리)
  방법  모델마다 C 에서 확신 ≥ 0.20 박스 (운용과 같은 4조각 · 경계 합치기) → 정답 (IoU ≥ 0.3 또는 중심 안) · 무시 영역 (≥ 50 %) 과 안 맞는 것
        → 모델끼리 IoU ≥ 0.5 묶음 → 이미 판정한 것 (cache) 빼고 크롭 시트 (8×5 · 144 px · 「번호 n모델 최고확신」)
  판정  <폴더>/verdict.json {"accept": [...], "unsure": [...]} (나머지 = 사람 아님) → write: accept = 정답 추가 (묶음 박스 평균) · unsure = 무시 영역
        원본은 data/test_real_c_v1/ 로 한 번만 보관
실행  python c_union.py sheets <모델> ... --out <폴더>   ·   python c_union.py write --out <폴더>
"""
import json, shutil, sys
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent; sys.path.insert(0, str(BASE))
from det_verify_data import detect, iou  # noqa: E402
TE = BASE / "data" / "test_real_c"


def gt_of(stem):
    lp = TE / "labels" / f"{stem}.txt"; g = []
    for l in lp.read_text().split("\n") if lp.exists() else []:
        v = l.split()
        if len(v) >= 5:
            cx, cy, w, h = (float(z) for z in v[1:5]); g.append([1920 * (cx - w / 2), 1080 * (cy - h / 2), 1920 * (cx + w / 2), 1080 * (cy + h / 2)])
    return np.array(g).reshape(-1, 4)


def ioa(b, B):
    if not len(B):
        return np.zeros(0)
    x1 = np.maximum(b[0], B[:, 0]); y1 = np.maximum(b[1], B[:, 1]); x2 = np.minimum(b[2], B[:, 2]); y2 = np.minimum(b[3], B[:, 3])
    return np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None) / max((b[2] - b[0]) * (b[3] - b[1]), 1e-6)


def sheets(models, out):
    from ultralytics import YOLO
    out.mkdir(parents=True, exist_ok=True); cf = out / "cands.json"
    C = json.load(open(cf)) if cf.exists() else []            # 이전 판정분 유지 (새 모델 것만 덧붙임)
    ign = json.load(open(TE / "ignore.json")).get("boxes", {}); start = len(C)
    for m in models:
        mdl = YOLO(str(BASE / "runs_person" / m / "weights" / "best.pt"))
        for p in sorted((TE / "images").glob("*.jpg")):
            img = cv2.imread(str(p)); g = gt_of(p.stem); ib = np.array(ign.get(p.stem, [])).reshape(-1, 4)
            for b, c in zip(*detect(mdl, img)):
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                if len(g) and ((iou(b, g) >= 0.3).any() or ((g[:, 0] <= cx) & (cx <= g[:, 2]) & (g[:, 1] <= cy) & (cy <= g[:, 3])).any()):
                    continue
                if len(ib) and (ioa(b, ib) >= 0.5).any():
                    continue
                same = [k for k in C if k["img"] == p.stem and iou(b, np.array([k["box"]]))[0] >= 0.5]
                if same:
                    k = same[0]; k["models"] = sorted(set(k["models"]) | {m}); k["conf"] = max(k["conf"], float(c)); k["boxes"].append([float(z) for z in b])
                else:
                    C.append({"i": len(C), "img": p.stem, "box": [float(z) for z in b], "boxes": [[float(z) for z in b]], "conf": float(c), "models": [m]})
    json.dump(C, open(cf, "w"))
    new = C[start:]; cells = []
    for k in new:
        img = cv2.imread(str(TE / "images" / f"{k['img']}.jpg")); x1, y1, x2, y2 = k["box"]; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        s = max(4 * max(x2 - x1, y2 - y1), 120); a, b = int(max(0, cx - s / 2)), int(max(0, cy - s / 2)); cr = img[b:int(b + s), a:int(a + s)].copy()
        cv2.rectangle(cr, (int(x1 - a) - 2, int(y1 - b) - 2), (int(x2 - a) + 2, int(y2 - b) + 2), (0, 0, 255), 1)
        cr = cv2.resize(cr, (144, 144), interpolation=cv2.INTER_CUBIC); cv2.rectangle(cr, (0, 0), (143, 13), (0, 0, 0), -1)
        cv2.putText(cr, f"{k['i']} n{len(k['models'])} {k['conf']:.2f}", (2, 10), 0, 0.36, (0, 255, 255), 1); cells.append(cr)
    for s in range(0, len(cells), 40):
        cs = cells[s:s + 40]; cs += [np.zeros_like(cells[0])] * (40 - len(cs))
        cv2.imwrite(str(out / f"u_{start + s:04d}.jpg"), np.vstack([np.hstack(cs[r * 8:(r + 1) * 8]) for r in range(5)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"후보 누적 {len(C)} · 새로 {len(new)} · 시트 {-(-len(new) // 40)}")


def write(out):
    C = json.load(open(out / "cands.json")); V = json.load(open(out / "verdict.json"))
    acc, uns = set(V.get("accept", [])), set(V.get("unsure", []))
    v1 = BASE / "data" / "test_real_c_v1"
    if not v1.exists():
        shutil.copytree(TE / "labels", v1 / "labels"); shutil.copy(TE / "ignore.json", v1 / "ignore.json")
    # 원본 (v1) 에서 다시 씀 — 몇 번 돌려도 같은 결과
    for f in (v1 / "labels").glob("*.txt"):
        shutil.copy(f, TE / "labels" / f.name)
    ig = json.load(open(v1 / "ignore.json")); add = 0
    for k in C:
        if k["i"] in acc:
            b = np.mean(np.array(k["boxes"]), 0)
            with open(TE / "labels" / f"{k['img']}.txt", "a") as f:
                f.write(f"0 {(b[0] + b[2]) / 3840:.6f} {(b[1] + b[3]) / 2160:.6f} {(b[2] - b[0]) / 1920:.6f} {(b[3] - b[1]) / 1080:.6f}\n"); add += 1
        elif k["i"] in uns:
            ig["boxes"].setdefault(k["img"], []).append(k["box"])
    json.dump(ig, open(TE / "ignore.json", "w"), ensure_ascii=False)
    m = json.load(open(TE / "manifest.json")); m["보강"] = f"c_union.py · 모델 후보 {len(C)} 중 사람 {add} 추가 · 애매 {len(uns)} 무시 (판정 Claude)"
    (TE / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1)); print("정답 추가", add, "· 무시", len(uns))


if __name__ == "__main__":
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    if sys.argv[1] == "sheets":
        sheets([a for a in sys.argv[2:] if not a.startswith("--") and a != str(out)], out)
    else:
        write(out)
