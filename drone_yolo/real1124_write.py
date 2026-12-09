"""
real1124_write.py — 11-24 실비행 학습 라벨 쓰기 (A · B 비행) — real1124_labels 분류 + 눈 판정 + 누운 사람 보정 → make_d1_data 입력 폴더

  입력  <판정 폴더>/verdict.json (확인 후보 accept · reject · unsure · lying / 채택 박스 pos_reject · pos_unsure · pos_lying)
        <판정 폴더>/pool.json · pos_sheets/pos_pool.json · refined.json (누운 사람 보정 · ok / 실패) · good_refine (눈으로 본 성공 목록)
  규칙  채택 (pos) = pos_reject 아니면 라벨 · 해질녘 영상 (사람 없음) 은 pos 전부 버림
        확인 후보 = accept 만 라벨 · unsure · 보정 실패 = 그 자리를 평균색으로 가림 (학습이 「사람 아님」 으로 배우지 않게)
        보정 성공 박스가 다른 박스를 60 % 넘게 품으면 그 박스 (몸 일부) 는 뺌 · 가린 곳 안 라벨도 뺌
  출력  data/real_flight/1124/<영상>/labeled/{images,labels} — 가림이 있는 장만 이미지 복사본 · 나머지는 링크
"""
import json, sys
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent; sys.path.insert(0, str(BASE))
from real1124_labels import classify, ROOT, KEY
from real1124_refine import dedupe

DUSK = {"52a4b1da", "c0378983", "9b0b75fa"}


def ioa(a, b):
    """a 가 b 안에 든 비율"""
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return max(0, x2 - x1) * max(0, y2 - y1) / max((a[2] - a[0]) * (a[3] - a[1]), 1e-6)


NEAR = {19, 217, 357, 416, 435, 461, 497, 512, 523, 535}   # 보간 박스가 어긋나 옆에 사람이 있던 후보 → 주변 ±130 px 가림


def main(D, vids, good):
    D = Path(D); V = json.load(open(D / "verdict.json")); pool = json.load(open(D / "pool.json"))
    pp = json.load(open(D.parent / "pos_sheets" / "pos_pool.json")); ref = json.load(open(D / "refined.json"))
    key = lambda v, k, b: (v, k, tuple(round(float(z), 1) for z in b))
    cpool = {key(p["vid"], p["k"], p["box"]): p["i"] for p in pool}; ppool = {key(p["vid"], p["k"], p["box"]): p["j"] for p in pp}
    acc, rej, uns, lyi = (set(V[k]) for k in ("accept", "reject", "unsure", "lying"))
    prej, puns, plyi = (set(V[k]) for k in ("pos_reject", "pos_unsure", "pos_lying"))
    lab, mask, rbox = {}, {}, {}
    # 누운 사람 보정 — 성공 = 보정 박스 라벨 · 실패 = 가림 (보정 박스가 사람을 품으면 그것, 아니면 원래 박스 중심 160 px 창)
    for name, r in ref.items():
        f = (r["vid"], r["frame"])
        if name in good:
            rbox.setdefault(f, []).append(r["new"])
        else:
            o, n = r["old"], r["new"]; big = (n[2] - n[0]) * (n[3] - n[1]) > 1.5 * (o[2] - o[0]) * (o[3] - o[1])
            if big:
                mask.setdefault(f, []).append(n)
            else:
                cx, cy = (o[0] + o[2]) / 2, (o[1] + o[3]) / 2; mask.setdefault(f, []).append([cx - 130, cy - 130, cx + 130, cy + 130])
    st = {}
    for v in vids:
        items, nkey = classify(v)
        for k, f, box, c, t, kind in items:
            fk = (v, f); ci = cpool.get(key(v, k, box)); pj = ppool.get(key(v, k, box))
            if kind == "pos":
                if v in DUSK or (pj is not None and pj in prej) or (ci is not None and ci in rej):
                    continue
                if pj is not None and pj in puns:
                    mask.setdefault(fk, []).append(box); continue
                if pj is not None and pj in plyi:
                    continue                                   # 보정 쪽에서 처리
                lab.setdefault(fk, []).append(box)
            else:
                if ci is None:
                    continue
                if ci in acc:
                    lab.setdefault(fk, []).append(box)
                elif ci in uns:
                    mask.setdefault(fk, []).append(box)
                elif ci in NEAR:
                    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2; mask.setdefault(fk, []).append([cx - 130, cy - 130, cx + 130, cy + 130])
                # reject · lying (보정 쪽) · 판정 안 됨 = 라벨 없음
        Dv = ROOT / v / "labeled"
        for sub in ("images", "labels"):
            (Dv / sub).mkdir(parents=True, exist_ok=True)
        fr = sorted(json.load(open(ROOT / v / "dets5.json"))); n_box = n_mask = n_img = 0
        for k in range(0, len(fr), KEY):
            f = fr[k]; fk = (v, f); R = dedupe(rbox.get(fk, [])); M = mask.get(fk, [])
            L = [b for b in lab.get(fk, []) if all(ioa(b, r) < 0.6 for r in R)]
            L = dedupe(L + R)
            L = [b for b in L if all(ioa(b, m) < 0.5 for m in M)]
            src = ROOT / v / "frames5" / f"{f}.jpg"; dst = Dv / "images" / f"{f}.jpg"
            if dst.exists() or dst.is_symlink():
                dst.unlink()
            if M:
                img = cv2.imread(str(src)); H, W = img.shape[:2]
                for m in M:
                    x1, y1, x2, y2 = int(max(0, m[0] - 3)), int(max(0, m[1] - 3)), int(min(W, m[2] + 3)), int(min(H, m[3] + 3))
                    ring = np.concatenate([img[max(0, y1 - 6):y1, x1:x2].reshape(-1, 3), img[y2:y2 + 6, x1:x2].reshape(-1, 3)]) if y2 > y1 and x2 > x1 else np.zeros((0, 3))
                    img[y1:y2, x1:x2] = ring.mean(0) if len(ring) else img[y1:y2, x1:x2].reshape(-1, 3).mean(0)
                cv2.imwrite(str(dst), img, [cv2.IMWRITE_JPEG_QUALITY, 95]); n_mask += len(M)
            else:
                dst.symlink_to(src.resolve())
            (Dv / "labels" / f"{f}.txt").write_text("".join(f"0 {(b[0] + b[2]) / 2 / 1920:.6f} {(b[1] + b[3]) / 2 / 1080:.6f} {(b[2] - b[0]) / 1920:.6f} {(b[3] - b[1]) / 1080:.6f}\n" for b in L))
            n_box += len(L); n_img += bool(L)
        st[v] = {"열쇠": nkey, "사람 있는 장": n_img, "박스": n_box, "가림": n_mask}
    print(json.dumps(st, ensure_ascii=False))
    json.dump(st, open(D / "write_stats.json", "w"), ensure_ascii=False)


if __name__ == "__main__":
    good = set(sys.argv[2].split(","))
    main(sys.argv[1], sys.argv[3:], good)
