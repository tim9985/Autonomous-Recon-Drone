"""
make_l_data.py — 11-27 L · P 팔 (실기체 창 비중 · 음성 창) 학습 목록 + 실기체 C 중복 뺀 평가셋 C3
  왜  D1 (실기체 창 1366 × 3 = 18.8 % · 음성 260 포함) 이 새 장소 디관앞의 가는 보행자 (20×60 px) 를 놓침 → 운동장 외우기 의심
  L   train_v12_f9x + A 양성 창 1106 × 1 (≈ 5.9 %) · 음성 창 없음
  P   train_v12_f9x + A 양성 창 1106 × 3 (≈ 15.8 %) · 음성 창 없음 (D1 과 음성만 다름)
  C3  data/test_real_c 에서 dg2 의 dg1 과 같은 사진 15장 뺌 (md5 · 11-27 발견) → 105장
실행  /home/se/miniconda3/envs/drone/bin/python make_l_data.py
"""
import hashlib, json, shutil
from pathlib import Path
B = Path(__file__).resolve().parent; L = B / "configs" / "lists"
st = {}
for f in ("f91", "f92"):
    v12 = [l.strip() for l in open(L / f"train_v12_{f}.txt") if l.strip()]
    s = set(v12); real = sorted({l.strip() for l in open(L / f"train_d1_{f}.txt") if l.strip() and l.strip() not in s})
    pos = [p for p in real if Path(p.replace("/images/", "/labels/")).with_suffix(".txt").read_text().strip()]
    for arm, rep in (("l", 1), ("p", 3)):
        (L / f"train_{arm}_{f}.txt").write_text("\n".join(v12 + pos * rep) + "\n")
        (B / "configs" / f"data_{arm}_{f}.yaml").write_text(
            f"# {arm}_{f} (11-27 {arm.upper()}) — train_v12_{f} + 실기체 A 양성 창 {len(pos)} × {rep} (음성 창 없음) · val = val_v12\n"
            f"train: {L}/train_{arm}_{f}.txt\nval: {L}/val_v12.txt\nnc: 1\nnames: ['person']\n")
        st[f"{arm}_{f}"] = {"목록": len(v12) + len(pos) * rep, "실기체 비중": round(len(pos) * rep / (len(v12) + len(pos) * rep), 3)}
    st[f"{f} 실기체 창"] = {"전체": len(real), "양성": len(pos)}
# C3
src, dst = B / "data" / "test_real_c", B / "data" / "test_real_c3"
if dst.exists(): shutil.rmtree(dst)
(dst / "images").mkdir(parents=True); (dst / "labels").mkdir()
seen, drop = {}, []
for p in sorted((src / "images").glob("*.jpg")):
    h = hashlib.md5(p.read_bytes()).hexdigest()
    if h in seen: drop.append(f"{p.stem} = {seen[h]}"); continue
    seen[h] = p.stem; shutil.copy(p, dst / "images" / p.name)
    lb = src / "labels" / f"{p.stem}.txt"
    if lb.exists(): shutil.copy(lb, dst / "labels" / lb.name)
ig = json.load(open(src / "ignore.json")); ig["boxes"] = {k: v for k, v in ig.get("boxes", {}).items() if k in seen.values()}
json.dump(ig, open(dst / "ignore.json", "w"), ensure_ascii=False)
m = json.load(open(src / "manifest.json")); m.update({"C3": f"test_real_c 에서 같은 사진 {len(drop)}장 뺌 (11-27) · {len(seen)}장", "뺀 것": drop})
(dst / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1)); (dst / "READY").touch()
st["C3"] = {"장": len(seen), "뺌": len(drop)}
json.dump(st, open(B / "metrics" / "l_data_stats.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(st, ensure_ascii=False))
