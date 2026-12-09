"""
real1124_gdino.py — 실기체 C (평가) 열쇠 프레임에 Grounding DINO base 두 번째 의견 (11-24 밤 · D1)

  왜  C 정답을 배포 모델 (v12) 후보만으로 만들면 v12 가 놓친 사람이 정답에서 빠져 v12 에 유리해진다
      → 학습 안 한 다른 모델 (GDINO · 「person.」 · 타일 4장) 후보를 더해 눈으로 판정
  출력  data/real_flight/1124/<영상>/gd1.json  {프레임: [[x1,y1,x2,y2,score], ...]}  (1 fps 열쇠 프레임 · score ≥ 0.20)
실행  /home/se/venvs/state/bin/python real1124_gdino.py <영상> ...
"""
import json, sys
from pathlib import Path

import cv2, numpy as np, torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

BASE = Path(__file__).resolve().parent
ROOT = BASE / "data" / "real_flight" / __import__("os").environ.get("REAL_DAY", "1124")   # 11-27: REAL_DAY=1127 로 다른 비행 날
GD = "IDEA-Research/grounding-dino-base"
BS = int(__import__("os").environ.get("GD_BS", "4"))
TILES = [(x, y) for y in (0, 360) for x in (0, 640)]


def nms(b, c, thr=0.6):
    if not len(b):
        return b, c
    k = cv2.dnn.NMSBoxes([[float(a), float(q), float(e - a), float(f - q)] for a, q, e, f in b], c.tolist(), 0.0, thr)
    k = np.array(k).ravel().astype(int) if len(k) else np.array([], int)
    return b[k], c[k]


@torch.no_grad()
def main(vids, thr=0.20):
    proc = AutoProcessor.from_pretrained(GD); m = AutoModelForZeroShotObjectDetection.from_pretrained(GD, torch_dtype=torch.float16).cuda().eval()
    for v in vids:
        fr = sorted(json.load(open(ROOT / v / "dets5.json")))[::5]; out = {}
        for f in fr:
            img = cv2.imread(str(ROOT / v / "frames5" / f"{f}.jpg")); crops = [img[y:y + 720, x:x + 1280] for x, y in TILES]
            ims = [Image.fromarray(cv2.cvtColor(c, cv2.COLOR_BGR2RGB)) for c in crops]
            res = []
            for i in range(0, 4, BS):                                            # 11-27: 학습과 GPU 를 같이 쓸 땐 GD_BS=1 (4 장 한 번은 메모리 넘침)
                inp = proc(images=ims[i:i + BS], text=["person."] * len(ims[i:i + BS]), return_tensors="pt").to("cuda"); inp["pixel_values"] = inp["pixel_values"].half()
                res += proc.post_process_grounded_object_detection(m(**inp), inp.input_ids, threshold=thr, text_threshold=thr, target_sizes=[c.shape[:2] for c in crops[i:i + BS]])
            b = np.concatenate([r["boxes"].float().cpu().numpy().reshape(-1, 4) + np.array([x, y, x, y], np.float32) for (x, y), r in zip(TILES, res)])
            s = np.concatenate([r["scores"].float().cpu().numpy().reshape(-1) for r in res])
            keep = ((b[:, 2] - b[:, 0]) < 600) & ((b[:, 3] - b[:, 1]) < 600)       # 타일 전체를 덮는 큰 박스 (장면 전체) 빼기
            b, s = nms(b[keep], s[keep])
            out[f] = [[round(float(z), 1) for z in bb] + [round(float(ss), 3)] for bb, ss in zip(b, s)]
        json.dump(out, open(ROOT / v / "gd1.json", "w"))
        print(f"{v}: 열쇠 {len(fr)} · GDINO 박스 {sum(len(x) for x in out.values())}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
