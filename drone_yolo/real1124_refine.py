"""
real1124_refine.py — 누운 · 웅크린 사람 박스를 몸 전체로 다시 잡기 (11-24 밤 · D1 라벨)

  왜  배포 v12 는 누운 사람을 머리 · 몸통 일부만 낮은 확신으로 잡는다 (박스 = 몸의 절반) → 그대로 라벨로 쓰면 「일부만 사람」 을 배운다
  방법 (후보 박스마다)  주변 창 (박스 3 배 · 최소 140 px) 테두리 띠의 중앙 색 = 바닥 (트랙 빨강 · 잔디 초록)
        → Lab 거리 > T 인 화소 = 전경 → 열림 (5×5) 으로 가는 흰 라인 지움 → 후보 박스와 겹치는 연결 성분들의 외곽 = 새 박스
        크기가 이상하면 (넓이 < 0.6 배 · > 6 배 · 가로세로 > 4) 원래 박스
  같은 장의 여러 후보가 같은 사람으로 모이면 IoU ≥ 0.5 를 하나로
"""
import cv2, numpy as np


def refine(img, box, T=28.0):
    H, W = img.shape[:2]; x1, y1, x2, y2 = box; w, h = x2 - x1, y2 - y1; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    s = max(3 * max(w, h), 140); a, b = int(max(0, cx - s / 2)), int(max(0, cy - s / 2)); c, d = int(min(W, cx + s / 2)), int(min(H, cy + s / 2))
    roi = img[b:d, a:c]; lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    rh, rw = lab.shape[:2]; m = max(3, int(0.1 * min(rh, rw)))
    ring = np.concatenate([lab[:m].reshape(-1, 3), lab[-m:].reshape(-1, 3), lab[:, :m].reshape(-1, 3), lab[:, -m:].reshape(-1, 3)])
    bg = np.median(ring, 0); dist = np.linalg.norm(lab - bg, axis=2)
    fg = (dist > T).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lb, st, _ = cv2.connectedComponentsWithStats(fg, 8)
    bx = np.array([x1 - a, y1 - b, x2 - a, y2 - b])
    sel = []
    for k in range(1, n):
        X, Y, Wc, Hc, A = st[k]
        if A < 30 or A > 0.5 * rh * rw:
            continue
        ix = max(0, min(X + Wc, bx[2]) - max(X, bx[0])); iy = max(0, min(Y + Hc, bx[3]) - max(Y, bx[1]))
        if ix * iy > 0.15 * min(Wc * Hc, w * h):
            sel.append((X, Y, X + Wc, Y + Hc))
    if not sel:
        return list(box), False
    s = np.array(sel); nb = [s[:, 0].min() + a - 1, s[:, 1].min() + b - 1, s[:, 2].max() + a + 1, s[:, 3].max() + b + 1]
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]; ar = (nw * nh) / max(w * h, 1)
    if ar < 0.6 or ar > 6 or max(nw / max(nh, 1), nh / max(nw, 1)) > 4:
        return list(box), False
    return [float(max(0, nb[0])), float(max(0, nb[1])), float(min(W, nb[2])), float(min(H, nb[3]))], True


def iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]); i = max(0, x2 - x1) * max(0, y2 - y1)
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def dedupe(boxes, thr=0.5):
    out = []
    for b in sorted(boxes, key=lambda z: -(z[2] - z[0]) * (z[3] - z[1])):
        if all(iou(b, o) < thr for o in out):
            out.append(b)
    return out
