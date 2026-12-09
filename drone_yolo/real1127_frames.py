"""
real1127_frames.py — 11-27 실비행 SD 원본 (드라이브 폴더 · 00058~00089) 중 비행 조각 00080~00088 → 5 fps 프레임
  00058~00079 · 00089 = 지상 시험 (책상 · 바닥 · 잔디 근접) → 안 씀
  영상 ≈ 87~90 fps (가변) → 시간 기준 0.2 초마다 한 장 · 1920×1080 JPEG 95
  출력  data/real_flight/1127/sd<번호>/frames5/f<번호 6자리>.jpg
실행  /home/se/miniconda3/envs/drone/bin/python real1127_frames.py
"""
from pathlib import Path
import cv2
B = Path(__file__).resolve().parent / "data" / "real_flight" / "1127"
for n in range(80, 89):
    src = B / "sd" / f"000{n}.mp4"; out = B / f"sd{n}" / "frames5"; out.mkdir(parents=True, exist_ok=True)
    c = cv2.VideoCapture(str(src)); nxt = 0.0; k = 0
    while True:
        ok, im = c.read()
        if not ok: break
        t = c.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if t + 1e-6 >= nxt:
            cv2.imwrite(str(out / f"f{k:06d}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 95]); k += 1; nxt += 0.2
    print(f"sd{n}", k, "장", flush=True)
