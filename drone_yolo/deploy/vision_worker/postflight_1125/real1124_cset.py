"""
real1124_cset.py — 실기체 C 평가셋 (D1 판정용 · 11-24 밤) — 학습에 안 쓴 영상 · 정답은 「후보 전부 눈으로 판정 + 전체 장면 훑기」

  C 영상  4933ef70 (운동장 2차 · 학습 A 와 같은 장소 다른 비행) → pg2  ·  1cf5105f · 7b812001 (디관앞 · 학습에 없는 장소) → dg1 · dg2
  후보    1 fps 열쇠 프레임마다 ① 배포 v12 탐지 conf ≥ 0.05 ② 추적 보간 ③ GDINO ≥ 0.20 중 v12 후보와 안 겹치는 것 (IoU < 0.3)
          → v12 후보만 쓰면 v12 가 놓친 사람이 정답에서 빠져 v12 에 유리 → 다른 모델 (GDINO) 후보도 같이 판정
  단계
    sheets  python real1124_cset.py sheets --out <폴더>           → 후보 크롭 시트 + pool.json
    scan    python real1124_cset.py scan --verdict <json> --out <폴더>  → 판정 반영 전체 장면 (4 장 / 시트 · 초록 = 사람 · 노랑 = 애매) — 놓친 사람 찾기
    write   python real1124_cset.py write --verdict <json>        → data/test_real_c/{images,labels} · ignore.json (애매 = 무시 영역) · manifest.json
            판정 json = {"accept": [...], "reject": [...], "unsure": [...], "add": {"<영상>/<프레임>": [[x1,y1,x2,y2], ...]}, "add_ignore": {...}}
            적지 않은 후보는 reject 로 본다
  채점  eval_test_v2.py --data data/test_real_c --tag test_real_c --merge edge --ignore data/test_real_c/ignore.json
"""
import argparse, json
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent
ROOT = BASE / "data" / "real_flight" / "1124"
FID = {"4933ef70": "pg2", "1cf5105f": "dg1", "7b812001": "dg2"}
TE = BASE / "data" / "test_real_c"
EXC = set()
EVERY = 2          # 열쇠 프레임 (1 fps) 중 2 장마다 = 0.5 fps (11-24 밤 · 눈 판정 시간)
GD_T = 0.30        # GDINO 두 번째 의견 문턱 (0.20 은 헛 후보가 너무 많음)


def iou(a, B):
    if not len(B):
        return np.zeros(0)
    B = np.asarray(B, np.float32)[:, :4]
    x1 = np.maximum(a[0], B[:, 0]); y1 = np.maximum(a[1], B[:, 1]); x2 = np.minimum(a[2], B[:, 2]); y2 = np.minimum(a[3], B[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (B[:, 2] - B[:, 0]) * (B[:, 3] - B[:, 1]) - inter + 1e-9)


def candidates(v):
    from real1124_labels import load, KEY
    d, fr, trk = load(v); gd = json.load(open(ROOT / v / "gd1.json")) if (ROOT / v / "gd1.json").exists() else {}
    conf_trk = {t for t, s in trk.items() if s["max"] >= 0.50 and s["n"] >= 5}; out = []
    for k in range(0, len(fr), KEY * EVERY):
        f = fr[k]; here = set(); boxes = []
        for b in d[f]:
            here.add(b[5]); boxes.append(b[:4]); out.append(dict(vid=v, k=k, frame=f, box=b[:4], conf=b[4], src="v12"))
        for t in conf_trk - here:
            at = trk[t]["at"]; prv = [k - a for a in (1, 2) if k - a in at]; nxt = [k + a for a in (1, 2) if k + a in at]
            if prv and nxt:
                p, q = prv[0], nxt[0]; w = (k - p) / (q - p); bp, bq = np.array(at[p][:4]), np.array(at[q][:4]); bb = (bp + w * (bq - bp)).round(1).tolist()
                boxes.append(bb); out.append(dict(vid=v, k=k, frame=f, box=bb, conf=0.0, src="interp"))
        for g in gd.get(f, []):
            if g[4] < GD_T:
                continue
            if not len(boxes) or iou(np.array(g[:4]), boxes).max() < 0.3:
                out.append(dict(vid=v, k=k, frame=f, box=g[:4], conf=g[4], src="gd"))
    return out, fr


def sheets(a):
    from real1124_labels import crop_cell
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); pool = []
    for v in FID:
        c, fr = candidates(v)
        print(f"{v} ({FID[v]}): 열쇠 {len(range(0, len(fr), 5 * EVERY))} · 후보 {len(c)} (v12 {sum(x['src'] == 'v12' for x in c)} · 보간 {sum(x['src'] == 'interp' for x in c)} · GDINO {sum(x['src'] == 'gd' for x in c)})")
        for x in c:
            x["i"] = len(pool); x["box"] = [round(float(z), 1) for z in x["box"]]; x["conf"] = round(float(x["conf"]), 3); pool.append(x)
    cells, cache = [], {}
    for p in pool:
        key = (p["vid"], p["frame"])
        if key not in cache:
            cache.clear(); cache[key] = cv2.imread(str(ROOT / p["vid"] / "frames5" / f"{p['frame']}.jpg"))
        tag = {"v12": f"{p['conf']:.2f}", "interp": "int", "gd": f"g{p['conf']:.2f}"}[p["src"]]
        cells.append(crop_cell(cache[key], p["box"], p["i"], S=144, tag=tag))
    C, R = 8, 5
    for s in range(0, len(cells), C * R):
        cs = cells[s:s + C * R]; cs += [np.zeros_like(cells[0])] * (C * R - len(cs))
        cv2.imwrite(str(out / f"csheet_{s // (C * R):03d}.jpg"), np.vstack([np.hstack(cs[r * C:(r + 1) * C]) for r in range(R)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    json.dump(pool, open(out / "pool.json", "w"), ensure_ascii=False)
    print(f"후보 {len(pool)} · 시트 {-(-len(cells) // (C * R))} → {out}")


def verdict(path):
    pool = json.load(open(Path(path).parent / "pool.json")); V = json.load(open(path))
    acc, uns = set(V.get("accept", [])), set(V.get("unsure", []))
    lab, ign = {}, {}
    for p in pool:
        key = f"{p['vid']}/{p['frame']}"
        if p["i"] in acc:
            lab.setdefault(key, []).append(p["box"])
        elif p["i"] in uns:
            ign.setdefault(key, []).append(p["box"])
    for key, bs in V.get("add", {}).items():
        lab.setdefault(key, []).extend(bs)
    for key, bs in V.get("add_ignore", {}).items():
        ign.setdefault(key, []).extend(bs)
    # 같은 사람에 후보가 둘 (v12 + 보간 등) 이면 하나만 — IoU ≥ 0.5 는 먼저 것 유지
    for key in lab:
        keep = []
        for b in lab[key]:
            if not keep or iou(np.array(b), keep).max() < 0.5:
                keep.append(b)
        lab[key] = keep
    return lab, ign


def scan(a):
    lab, ign = verdict(a.verdict); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); tiles = []
    for v in FID:
        fr = sorted(json.load(open(ROOT / v / "dets5.json")))[::5 * EVERY]
        for f in fr:
            im = cv2.imread(str(ROOT / v / "frames5" / f"{f}.jpg")); key = f"{v}/{f}"
            for b in lab.get(key, []):
                cv2.rectangle(im, (int(b[0]) - 3, int(b[1]) - 3), (int(b[2]) + 3, int(b[3]) + 3), (0, 255, 0), 2)
            for b in ign.get(key, []):
                cv2.rectangle(im, (int(b[0]) - 3, int(b[1]) - 3), (int(b[2]) + 3, int(b[3]) + 3), (0, 255, 255), 2)
            im = cv2.resize(im, (960, 540), interpolation=cv2.INTER_AREA)
            cv2.rectangle(im, (0, 0), (330, 22), (0, 0, 0), -1); cv2.putText(im, f"{v}/{f} n={len(lab.get(key, []))}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            tiles.append(im)
    for s in range(0, len(tiles), 4):
        t = tiles[s:s + 4] + [np.zeros_like(tiles[0])] * (4 - len(tiles[s:s + 4]))
        cv2.imwrite(str(out / f"scan_{s // 4:03d}.jpg"), np.vstack([np.hstack(t[:2]), np.hstack(t[2:])]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"장면 {len(tiles)} · 시트 {-(-len(tiles) // 4)} → {out}")


def write(a):
    global EXC
    EXC = set(json.load(open(a.verdict)).get("exclude_frames", []))
    lab, ign = verdict(a.verdict)
    for d in (TE / "images", TE / "labels"):
        d.mkdir(parents=True, exist_ok=True)
    ig = {"version": 1, "made": "real1124_cset.py — 애매 (눈으로 사람인지 못 가림) = 세지 않음", "roi": {}, "boxes": {}}; n_img = n_ppl = n_neg = 0
    for v, fid in FID.items():
        fr = sorted(json.load(open(ROOT / v / "dets5.json")))[::5 * EVERY]
        for f in fr:
            if f"{v}/{f}" in EXC:
                continue
            key = f"{v}/{f}"; stem = f"real_{fid}_{f.replace('_', '')}"
            dst = TE / "images" / f"{stem}.jpg"
            if not dst.exists():
                dst.write_bytes((ROOT / v / "frames5" / f"{f}.jpg").read_bytes())
            bs = lab.get(key, [])
            (TE / "labels" / f"{stem}.txt").write_text("".join(f"0 {(b[0] + b[2]) / 2 / 1920:.6f} {(b[1] + b[3]) / 2 / 1080:.6f} {(b[2] - b[0]) / 1920:.6f} {(b[3] - b[1]) / 1080:.6f}\n" for b in bs))
            if ign.get(key):
                ig["boxes"][stem] = ign[key]
            n_img += 1; n_ppl += len(bs); n_neg += not bs
    json.dump(ig, open(TE / "ignore.json", "w"), ensure_ascii=False)
    (TE / "manifest.json").write_text(json.dumps({"목적": "D1 판정 — 실기체 C (학습 미사용 · 11-21~24 영상)", "영상": FID, "장수": n_img, "사람": n_ppl, "빈 장": n_neg,
                                                  "정답": "v12 · 추적 보간 · GDINO 후보를 Claude 가 눈으로 판정 + 전체 장면 훑기 (사람 검수 전)", "입력": "1920×1080 · 4조각"}, ensure_ascii=False, indent=1))
    print(f"C 평가셋 {n_img} 장 · 사람 {n_ppl} · 빈 장 {n_neg} · 애매 {sum(len(x) for x in ig['boxes'].values())} → {TE}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=("sheets", "scan", "write")); ap.add_argument("--out"); ap.add_argument("--verdict")
    a = ap.parse_args(); {"sheets": sheets, "scan": scan, "write": write}[a.cmd](a)
