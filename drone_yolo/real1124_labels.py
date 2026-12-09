"""
real1124_labels.py — 11-24 실비행 라벨 (D1 · 11-24 밤 · 사람 손 대신 「모델 + 추적 + 눈 확인」)

  배경  D1 계획은 「label_draft 초안 → 사람이 고침」 인데 다음 날 08 시까지라 사람이 고칠 시간이 없다
        → 배포 모델 v12_f91_swa15 의 5 fps 탐지 + BoT-SORT 추적으로 초안을 만들고, 애매한 박스만 크롭 시트로 눈으로 판정 (Claude)
  규칙 (1 fps 열쇠 프레임 = 5 fps 의 5 장마다)
        채택   conf ≥ 0.40  또는  conf ≥ 0.10 이고 그 추적이 (최고 conf ≥ 0.50 · 길이 ≥ 5 장 = 1 초)
        확인   위에 안 들고 conf ≥ 0.15  ·  또는 conf ≥ 0.05 이고 추적 (최고 ≥ 0.25 · 길이 ≥ 5)
               ·  확인된 추적이 앞뒤 (±2 장) 에 있는데 이 장에서만 빠짐 → 앞뒤 박스 보간
        나머지 배경 (라벨 없음)
  단계
    sheets  python real1124_labels.py sheets <영상> ... --out <시트 폴더>       → 확인 후보 크롭 시트 (24 칸) + pool.json
    write   python real1124_labels.py write <영상> ... --verdict <판정 json>   → <영상>/labeled/{images,labels} (열쇠 프레임만)
            판정 json = {"reject": [후보 번호...], "accept": [후보 번호...]}  (적지 않은 「확인」 후보는 버림 = 배경)
            --mask-unsure : 판정 「애매」 (json "unsure") 는 학습 창에서 평균색으로 가림 (make_d1_data 의 25 % 규칙과 같은 처리)
"""
import argparse, json, random
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent
ROOT = BASE / "data" / "real_flight" / __import__("os").environ.get("REAL_DAY", "1124")   # 11-27: REAL_DAY=1127 로 다른 비행 날
KEY = 5            # 5 fps → 1 fps


def load(v):
    d = json.load(open(ROOT / v / "dets5.json")); fr = sorted(d)
    trk = {}
    for k, f in enumerate(fr):
        for b in d[f]:
            if b[5] >= 0:
                t = trk.setdefault(b[5], {"max": 0.0, "n": 0, "at": {}}); t["max"] = max(t["max"], b[4]); t["n"] += 1; t["at"][k] = b
    return d, fr, trk


def classify(v):
    d, fr, trk = load(v); out = []      # (k, frame, box, conf, tid, kind)
    conf_trk = {t for t, s in trk.items() if s["max"] >= 0.50 and s["n"] >= 5}
    for k in range(0, len(fr), KEY):
        f = fr[k]; here = set()
        for b in d[f]:
            c, t = b[4], b[5]; s = trk.get(t, {"max": 0, "n": 0}); here.add(t)
            if c >= 0.40 or (c >= 0.10 and t in conf_trk):
                kind = "pos"
            elif c >= 0.15 or (c >= 0.05 and s["max"] >= 0.25 and s["n"] >= 5):
                kind = "check"
            else:
                continue
            out.append((k, f, b[:4], c, t, kind))
        for t in conf_trk - here:           # 이 장에서만 빠진 확인된 추적 → 앞뒤 보간
            at = trk[t]["at"]; prv = [k - a for a in (1, 2) if k - a in at]; nxt = [k + a for a in (1, 2) if k + a in at]
            if prv and nxt:
                p, q = prv[0], nxt[0]; w = (k - p) / (q - p); bp, bq = np.array(at[p][:4]), np.array(at[q][:4])
                out.append((k, f, (bp + w * (bq - bp)).round(1).tolist(), 0.0, t, "interp"))
    return out, len(range(0, len(fr), KEY))


def crop_cell(img, box, idx, S=192, tag=""):
    H, W = img.shape[:2]; x1, y1, x2, y2 = box; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    side = max(4 * max(x2 - x1, y2 - y1), 128); a, b = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
    c, d = int(min(W, a + side)), int(min(H, b + side)); a, b = max(0, c - int(side)), max(0, d - int(side))
    cr = img[b:d, a:c].copy(); sc = S / max(cr.shape[:2])
    cr = cv2.resize(cr, (max(1, int(cr.shape[1] * sc)), max(1, int(cr.shape[0] * sc))), interpolation=cv2.INTER_CUBIC)
    cell = np.zeros((S, S, 3), np.uint8); cell[:cr.shape[0], :cr.shape[1]] = cr
    p1 = (int((x1 - a) * sc) - 2, int((y1 - b) * sc) - 2); p2 = (int((x2 - a) * sc) + 2, int((y2 - b) * sc) + 2)
    cv2.rectangle(cell, p1, p2, (0, 0, 255), 1)
    cv2.rectangle(cell, (0, 0), (S - 1, 16), (0, 0, 0), -1); cv2.putText(cell, f"{idx} {tag}", (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1)
    return cell


def sheets(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); pool = []; rng = random.Random(0)
    for v in a.vids:
        items, nkey = classify(v)
        chk = [x for x in items if x[5] in ("check", "interp")]; pos = [x for x in items if x[5] == "pos"]
        spot = rng.sample(pos, min(len(pos), a.spot))
        print(f"{v}: 열쇠 {nkey} · 채택 {len(pos)} · 확인 {sum(x[5] == 'check' for x in items)} · 보간 {sum(x[5] == 'interp' for x in items)} · 표본 {len(spot)}")
        for x in chk + spot:
            pool.append({"i": len(pool), "vid": v, "k": x[0], "frame": x[1], "box": [round(float(z), 1) for z in x[2]], "conf": round(float(x[3]), 3), "tid": int(x[4]), "kind": x[5] if x in chk else "spot"})
    cache = {}
    cells = []
    for p in pool:
        key = (p["vid"], p["frame"])
        if key not in cache:
            cache.clear(); cache[key] = cv2.imread(str(ROOT / p["vid"] / "frames5" / f"{p['frame']}.jpg"))
        tag = {"check": f"{p['conf']:.2f}", "interp": "int", "spot": f"s{p['conf']:.2f}"}[p["kind"]]
        cells.append(crop_cell(cache[key], p["box"], p["i"], tag=tag))
    C, R = 6, 4
    for s in range(0, len(cells), C * R):
        cs = cells[s:s + C * R]; cs += [np.zeros_like(cells[0])] * (C * R - len(cs))
        cv2.imwrite(str(out / f"sheet_{s // (C * R):03d}.jpg"), np.vstack([np.hstack(cs[r * C:(r + 1) * C]) for r in range(R)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    json.dump(pool, open(out / "pool.json", "w"), ensure_ascii=False)
    print(f"후보 {len(pool)} · 시트 {-(-len(cells) // (C * R))} → {out}")


def write(a):
    pool = json.load(open(Path(a.verdict).parent / "pool.json")); V = json.load(open(a.verdict))
    rej, acc, uns = set(V.get("reject", [])), set(V.get("accept", [])), set(V.get("unsure", []))
    by = {}
    for p in pool:
        by.setdefault((p["vid"], p["k"], tuple(p["box"])), p)
    stats = {}
    for v in a.vids:
        items, nkey = classify(v); D = ROOT / v / "labeled"
        for sub in ("images", "labels"):
            (D / sub).mkdir(parents=True, exist_ok=True)
        lab, mask = {}, {}
        for k, f, box, c, t, kind in items:
            p = by.get((v, k, tuple(round(float(z), 1) for z in box)))
            i = p["i"] if p else None
            if kind == "pos":
                ok = i not in rej                         # 표본 검사에서 버린 것만 뺌
            else:
                ok = i in acc
            if i in uns:
                mask.setdefault(f, []).append(box); continue
            if ok:
                lab.setdefault(f, []).append(box)
        fr = sorted(json.load(open(ROOT / v / "dets5.json")))
        for k in range(0, len(fr), KEY):
            f = fr[k]; src = ROOT / v / "frames5" / f"{f}.jpg"; dst = D / "images" / f"{f}.jpg"
            if not dst.exists():
                dst.symlink_to(src.resolve())
            rows = [f"0 {(b[0] + b[2]) / 2 / 1920:.6f} {(b[1] + b[3]) / 2 / 1080:.6f} {(b[2] - b[0]) / 1920:.6f} {(b[3] - b[1]) / 1080:.6f}" for b in lab.get(f, [])]
            (D / "labels" / f"{f}.txt").write_text("\n".join(rows) + ("\n" if rows else ""))
        if mask:
            json.dump(mask, open(D / "mask.json", "w"))
        stats[v] = {"열쇠": nkey, "사람 있는 장": len(lab), "박스": sum(len(x) for x in lab.values()), "가림": sum(len(x) for x in mask.values())}
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=("sheets", "write")); ap.add_argument("vids", nargs="+")
    ap.add_argument("--out"); ap.add_argument("--verdict"); ap.add_argument("--spot", type=int, default=24)
    a = ap.parse_args(); sheets(a) if a.cmd == "sheets" else write(a)
