"""
color_seg_probe.py — 11-25 S 상의 색: 사람 분할 (SAM) 뒤 상의만 (판정 기준 = obsidian `_학습 큐` 「11-25 S」)

  M0  배포 판 (rt_color.SiglipColorProfiler · 박스 위 10~62 % · 잔디 · 남색 문턱)
  S1  SAM vit-base (박스 프롬프트) 사람 마스크 → 상의 = 마스크 세로 18~55 % (누움 = 마스크 전체) → Lab 3군집 · 가장 큰 군집 → 12색 원형 거리
  S2  같은 상의 마스크 · 마스크 밖을 상의 화소로 inpaint (Telea) 해 상의 외접 사각형만 → SigLIP (M0 와 같은 문장 · 잔디 · 남색)
  S3  S2 · M0 확률 평균
  셋  U · N · E (드론 · 판정) · P · D · V (확인) — data/raw/color/_lab/*.pkl (color_lab.py build)
  출력 metrics/color_seg_probe.json · 마스크 캐시 data/raw/color/_lab/sam_masks_<셋>.pkl (git 밖)
실행  /home/se/venvs/state/bin/python color_seg_probe.py [U N E P D V] [--real]
"""
import json, pickle, sys, time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
LAB = BASE.parent / "data" / "raw" / "color" / "_lab"
PACK = BASE / "runs_person" / "_pack_v12w_real" / "color_siglip2"
BRANCH = Path("/tmp/claude-1001/-home-se-JupyterLAB/045b20e4-d470-498b-9c9e-d16029fae9e9/scratchpad/repo/cp1/server")
sys.path.insert(0, str(BRANCH))
from app.vision_core.rt_color import SiglipColorProfiler, COLORS  # noqa: E402
sys.path.insert(0, str(BASE))
from color_lab import metrics, boot  # noqa: E402

PROTO = {"red": (200, 30, 35), "orange": (240, 130, 30), "yellow": (230, 210, 50), "green": (45, 140, 60), "blue": (45, 95, 205), "navy": (28, 38, 85),
         "purple": (120, 55, 150), "pink": (240, 135, 175), "white": (235, 235, 235), "gray": (128, 128, 128), "black": (25, 25, 28), "brown": (120, 78, 42)}
PL = np.array([cv2.cvtColor(np.uint8([[PROTO[c][::-1]]]), cv2.COLOR_BGR2LAB)[0, 0].astype(float) for c in COLORS])
PL[:, 0] *= 100 / 255; PL[:, 1:] -= 128


class SAM:
    def __init__(self):
        import torch
        from transformers import SamModel, SamProcessor
        self.t = torch; self.p = SamProcessor.from_pretrained("facebook/sam-vit-base")
        self.m = SamModel.from_pretrained("facebook/sam-vit-base").cuda().eval()

    def __call__(self, frame, box):
        from PIL import Image
        im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        inp = self.p(im, input_boxes=[[[float(v) for v in box]]], return_tensors="pt").to("cuda")
        with self.t.no_grad():
            out = self.m(**inp, multimask_output=True)
        masks = self.p.image_processor.post_process_masks(out.pred_masks.cpu(), inp["original_sizes"].cpu(), inp["reshaped_input_sizes"].cpu())[0][0]
        k = int(out.iou_scores[0, 0].argmax()); return masks[k].numpy().astype(bool), float(out.iou_scores[0, 0, k])


def upper_mask(mask, box, pose):
    x1, y1, x2, y2 = (int(round(v)) for v in box)
    m = np.zeros_like(mask); m[max(0, y1):y2, max(0, x1):x2] = mask[max(0, y1):y2, max(0, x1):x2]
    if pose == "lying" or m.sum() < 12:
        return m
    ys = np.where(m.any(1))[0]; top, bot = ys.min(), ys.max(); h = bot - top + 1
    u = np.zeros_like(m); a, b = top + int(0.18 * h), top + int(0.55 * h) + 1
    u[a:b] = m[a:b]
    return u if u.sum() >= 8 else m


def s1_probs(frame, um, tau=12.0):
    px = frame[um]
    if len(px) < 8:
        return None
    lab = cv2.cvtColor(px.reshape(-1, 1, 3), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    k = min(3, len(lab))
    _, lbl, cen = cv2.kmeans(lab, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.5), 3, cv2.KMEANS_PP_CENTERS)
    c = cen[np.bincount(lbl.ravel(), minlength=k).argmax()].astype(float); c[0] *= 100 / 255; c[1:] -= 128
    d = np.linalg.norm(PL - c, axis=1); e = np.exp(-(d - d.min()) / tau); return e / e.sum()


def s2_crop(frame, um):
    ys, xs = np.where(um)
    if len(ys) < 8:
        return None
    y1, y2, x1, x2 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = frame[y1:y2, x1:x2].copy(); keep = um[y1:y2, x1:x2]
    if (~keep).any():
        crop = cv2.inpaint(crop, (~keep).astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)
    return crop


def run(name, sam, prof):
    items = pickle.load(open(LAB / f"{name}.pkl", "rb"))
    mc = LAB / f"sam_masks_{name}.pkl"; cache = pickle.load(open(mc, "rb")) if mc.exists() else {}
    P = {k: [] for k in ("M0", "S1", "S2", "S3")}; t_sam = []
    for i, it in enumerate(items):
        fr, box = it["frame"], it["box"]; pose = it.get("pose") or it.get("gt_pose")
        if i not in cache:
            t0 = time.time(); cache[i] = sam(fr, box); t_sam.append(time.time() - t0)
        mask, _ = cache[i]
        r = prof.profile(fr, box, pose); m0 = np.array([r["probs"][c] for c in COLORS]) if r["status"] == "ok" else None
        um = upper_mask(mask, box, pose)
        s1 = s1_probs(fr, um); cr = s2_crop(fr, um)
        s2 = prof._probs(prof.logits([cr])[0]) if cr is not None and cr.shape[0] >= 4 and cr.shape[1] >= 3 else m0
        s3 = None if m0 is None or s2 is None else (m0 + s2) / 2
        for k, v in zip(("M0", "S1", "S2", "S3"), (m0, s1 if s1 is not None else m0, s2, s3 if s3 is not None else m0)):
            P[k].append(v)
    pickle.dump(cache, open(mc, "wb"))
    out = {}; tops = {}
    for k, pr in P.items():
        o, t1 = metrics(items, pr, "N" if name == "N" else name); tops[k] = t1
        out[k] = {kk: o[kk] for kk in ("장", "1순위", "색 균형 1순위", "색별 1순위")}
    for k in ("S1", "S2", "S3"):
        out[k]["짝 구간 vs M0"] = boot(items, tops["M0"], tops[k], "U" if name in ("U", "E", "P", "D", "V") else "N")
    out["sam_ms"] = round(1000 * float(np.median(t_sam)), 1) if t_sam else None
    return out


def real_pink(sam, prof):
    """실비행 빨간 트랙 위 사람 — 11-24 라벨 (사람 박스) 의 pink 비율 · 정답 없음"""
    D = BASE / "data" / "real_flight" / "1124" / "984e309a" / "labeled"; c = defaultdict(lambda: defaultdict(int)); n = 0
    for lp in sorted((D / "labels").glob("*.txt"))[::3]:
        rows = [l.split() for l in lp.read_text().split("\n") if l.strip()]
        if not rows:
            continue
        fr = cv2.imread(str(D / "images" / f"{lp.stem}.jpg"))
        for r in rows:
            cx, cy, w, h = (float(v) for v in r[1:5]); box = (1920 * (cx - w / 2), 1080 * (cy - h / 2), 1920 * (cx + w / 2), 1080 * (cy + h / 2))
            hsv = cv2.cvtColor(fr[int(box[1]):int(box[3]) + 1, int(box[0]):int(box[2]) + 1], cv2.COLOR_BGR2HSV)
            if (((hsv[..., 0] < 10) | (hsv[..., 0] > 165)) & (hsv[..., 1] > 80)).mean() < 0.2:      # 빨간 바닥 위 사람만
                continue
            mask, _ = sam(fr, box); um = upper_mask(mask, box, None)
            r0 = prof.profile(fr, box, None); m0 = np.array([r0["probs"][cc] for cc in COLORS])
            s1 = s1_probs(fr, um); cr = s2_crop(fr, um); s2 = prof._probs(prof.logits([cr])[0]) if cr is not None and cr.shape[0] >= 4 else m0
            for k, v in (("M0", m0), ("S1", s1 if s1 is not None else m0), ("S2", s2), ("S3", (m0 + s2) / 2)):
                c[k][COLORS[int(np.argmax(v))]] += 1
            n += 1
    return {"사람 박스": n, **{k: dict(sorted(v.items(), key=lambda x: -x[1])) for k, v in c.items()}}


if __name__ == "__main__":
    sets = [a for a in sys.argv[1:] if not a.startswith("--")] or ["U", "N", "E", "P", "D", "V"]
    sam, prof = SAM(), SiglipColorProfiler(str(PACK))
    res = {}
    out_p = BASE / "metrics" / "color_seg_probe.json"
    if out_p.exists():
        res = json.load(open(out_p))
    for s in sets:
        t = time.time(); res[s] = run(s, sam, prof)
        print(s, {k: (v["색 균형 1순위"], v.get("짝 구간 vs M0")) for k, v in res[s].items() if isinstance(v, dict)}, "sam ms", res[s]["sam_ms"], f"{time.time() - t:.0f}s", flush=True)
        json.dump(res, open(out_p, "w"), ensure_ascii=False, indent=1)
    if "--real" in sys.argv:
        res["real_pink"] = real_pink(sam, prof); print(res["real_pink"]); json.dump(res, open(out_p, "w"), ensure_ascii=False, indent=1)
