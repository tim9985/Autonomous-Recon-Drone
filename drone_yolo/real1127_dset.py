"""
real1127_dset.py — 11-27 해질녘 실비행 평가셋 D (real1124_cset.py 를 그대로 쓰고 영상 · 출력만 바꿈)
  영상  SD 원본 00080~00088 (운동장 · 테니스장 · 해질녘~밤 · 고도 ~39 m) → sd80~sd88 (real1127_frames.py)
  ⚠ 장소는 학습 A (운동장) · B (해질녘 코트) 와 겹침 → 장소 분리 아님 · 「해질녘 · 높은 고도 · 다른 날」 참고 평가
  후보 · 판정 · 쓰기 = real1124_cset (v12 ≥ 0.05 + 추적 보간 + GDINO ≥ 0.30 → 눈 판정 · 전체 장면 훑기) · 0.33 fps (EVERY 3)
  출력  data/test_real_d/{images,labels} · ignore.json · manifest.json
실행  REAL_DAY=1127 python real1127_dset.py sheets|scan|write --out <폴더> [--verdict <json>]
"""
import os, sys
os.environ.setdefault("REAL_DAY", "1127")
import real1124_cset as C
C.ROOT = C.BASE / "data" / "real_flight" / "1127"
C.FID = {f"sd{n}": f"d{n}" for n in range(80, 89)}
C.TE = C.BASE / "data" / "test_real_d"
C.EVERY = 3
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=("sheets", "scan", "write")); ap.add_argument("--out"); ap.add_argument("--verdict")
    a = ap.parse_args(); {"sheets": C.sheets, "scan": C.scan, "write": C.write}[a.cmd](a)
