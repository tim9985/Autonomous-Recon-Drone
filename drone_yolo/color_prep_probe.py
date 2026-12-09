"""
color_prep_probe.py — 11-25 P 상의 색: SigLIP 전 영상 전처리 (햇빛 · 블러) (판정 기준 = obsidian `_학습 큐` 「11-25 P」)

  M0 배포 판 그대로 · W1 회색 세계 WB · W2 Shades-of-Gray (p=6) · L1 감마 노출 · L2 CLAHE (L) · B1 언샤프 (크롭) · B2 224 확대 Lanczos + 언샤프 · WB = W2 + B2
  WB · 노출은 캐시 프레임 (사람 둘레 25 %) 에 → 「국소」 · 블러는 상의 크롭에
실행  /home/se/venvs/state/bin/python color_prep_probe.py
"""
import json, pickle, sys, time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parent
LAB = BASE.parent / "data" / "raw" / "color" / "_lab"
PACK = BASE / "runs_person" / "_pack_v12w_real" / "color_siglip2"
sys.path.insert(0, "/tmp/claude-1001/-home-se-JupyterLAB/045b20e4-d470-498b-9c9e-d16029fae9e9/scratchpad/repo/cp1/server")
from app.vision_core.rt_color import SiglipColorProfiler, COLORS  # noqa: E402
sys.path.insert(0, str(BASE))
from color_lab import metrics, boot  # noqa: E402


def wb_sog(img, p):
    f = img.astype(np.float32) + 1.0
    ill = (f.reshape(-1, 3) ** p).mean(0) ** (1 / p) if p < 50 else f.reshape(-1, 3).max(0)
    g = ill.mean() / ill
    return np.clip(f * g, 0, 255).astype(np.uint8)


def gamma_exposure(img, target=0.45):
    v = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 2].astype(np.float32) / 255
    m = float(np.clip(np.median(v), 0.05, 0.95)); g = np.log(target) / np.log(m); g = float(np.clip(g, 0.5, 2.0))
    lut = np.clip(((np.arange(256) / 255.0) ** g) * 255, 0, 255).astype(np.uint8)
    return cv2.LUT(img, lut)


def clahe_l(img):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB); lab[..., 0] = cv2.createCLAHE(2.0, (4, 4)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def unsharp(img, s=1.0, a=0.8):
    bl = cv2.GaussianBlur(img, (0, 0), s)
    return cv2.addWeighted(img, 1 + a, bl, -a, 0)


FRAME = {"M0": None, "W1": lambda f: wb_sog(f, 1), "W2": lambda f: wb_sog(f, 6), "L1": gamma_exposure, "L2": clahe_l,
         "B1": None, "B2": None, "WB": lambda f: wb_sog(f, 6)}


def make_prep(prof, kind):
    size = prof.size

    def prep_default(crop):
        im = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)).resize((size, size), Image.BILINEAR)
        return (np.asarray(im, np.float32) / 255.0 - 0.5) / 0.5

    def prep_b1(crop):
        return prep_default(unsharp(crop, 0.8, 0.8))

    def prep_b2(crop):
        up = cv2.resize(crop, (size, size), interpolation=cv2.INTER_LANCZOS4)
        up = unsharp(up, 1.5, 0.6)
        return (cv2.cvtColor(up, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0 - 0.5) / 0.5
    return {"B1": prep_b1, "B2": prep_b2, "WB": prep_b2}.get(kind, prep_default)


def main():
    prof = SiglipColorProfiler(str(PACK)); res = {}; timing = {}
    for name in ("U", "N", "E", "P", "D", "V"):
        items = pickle.load(open(LAB / f"{name}.pkl", "rb")); P = {}
        for kind in FRAME:
            prof._prep = make_prep(prof, kind); fn = FRAME[kind]; preds = []; t0 = time.time()
            for it in items:
                fr = fn(it["frame"]) if fn else it["frame"]
                r = prof.profile(fr, it["box"], it.get("pose") or it.get("gt_pose"))
                preds.append(np.array([r["probs"][c] for c in COLORS]) if r["status"] == "ok" else None)
            timing[kind] = round(1000 * (time.time() - t0) / len(items), 2); P[kind] = preds
        out, tops = {}, {}
        for kind, pr in P.items():
            o, t1 = metrics(items, pr, "N" if name == "N" else name); tops[kind] = t1
            out[kind] = {"색 균형 1순위": o["색 균형 1순위"], "1순위": o["1순위"]}
        for kind in P:
            if kind != "M0":
                out[kind]["짝 구간 vs M0"] = boot(items, tops["M0"], tops[kind], "N" if name == "N" else "U")
        res[name] = out
        print(name, {k: (v["색 균형 1순위"], v.get("짝 구간 vs M0")) for k, v in out.items()}, flush=True)
    res["ms_per_person"] = timing
    drone = {k: round(float(np.mean([res[s][k]["색 균형 1순위"] for s in "UNE"])), 3) for k in FRAME}
    res["드론 3셋 평균"] = drone; print("드론 평균", drone, "ms", timing)
    json.dump(res, open(BASE / "metrics" / "color_prep_probe.json", "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
