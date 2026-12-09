"""
make_h_data.py — 11-25 H 오답노트 (실기체 헛탐지 중심 창) 학습 데이터 · 판정 = obsidian `_학습 큐` 「11-25 H」

  헛탐지  configs/h_fp/ — 11-24 실기체 라벨 때 눈으로 「사람 아님」 판정한 배포 v12 박스 (Claude · 사람 검수 전)
          운동장 984e309a (A 장소) 확인 후보 reject + 채택 박스 중 pos_reject · 해질녘 코트 3편 (B 장소) reject · 보간 (interp) 빈 박스는 뺌
          C 장소 (운동장 2차 · 디관앞) 는 쓰지 않음 (평가 전용)
  창      헛탐지 박스를 가운데 둔 1280×720 (프레임 안으로 밀어 넣음 · 확대 없음) · 같은 장 · 같은 창은 하나만
          이미지 = 11-24 라벨 폴더 (애매 영역은 이미 평균색으로 가림) · 라벨 = 그 장의 사람 박스 (make_d1_data.window · 25 % 규칙)
          → 창 안에 사람이 있으면 사람 라벨 + 헛탐지는 배경 · 없으면 음성 창
  양      창 전체 ≤ --cap (기본 900 · 목록의 ≈ 5 %) · 반복 없음 · 음성 몫이 목록 전체 6.5 % 를 넘지 않게
  출력    data/det_h/{images,labels}/train_h · configs/lists/train_h_f91.txt (= train_v12_f91 + 창) · _f92 · train_dh_f91 (= train_d1_f91 + 창)
          configs/data_h_f91.yaml · data_h_f92.yaml · data_dh_f91.yaml · metrics/h_data_stats.json · logs/h_check.jpg
실행  /home/se/miniconda3/envs/drone/bin/python make_h_data.py
"""
import json, random, sys
from collections import Counter
from pathlib import Path

import cv2, numpy as np

BASE = Path(__file__).resolve().parent; sys.path.insert(0, str(BASE))
from make_d1_data import window, read_yolo, CW, CH  # noqa: E402

L = BASE / "configs" / "lists"; HF = BASE / "configs" / "h_fp"; RF = BASE / "data" / "real_flight" / "1124"
OUT = BASE / "data" / "det_h"


def fp_boxes():
    pool = json.load(open(HF / "pool.json")); V = json.load(open(HF / "verdict.json")); pp = json.load(open(HF / "pos_pool.json"))
    rej, prej = set(V["reject"]), set(V["pos_reject"]); out = []
    for p in pool:
        if p["i"] in rej and p["kind"] != "interp":
            out.append((p["vid"], p["frame"], p["box"]))
    for p in pp:
        if p["j"] in prej:
            out.append((p["vid"], p["frame"], p["box"]))
    return out


def main(cap=900, neg_frac_max=0.065):
    rng = random.Random(0); fps = fp_boxes(); rng.shuffle(fps)
    for d in (OUT / "images" / "train_h", OUT / "labels" / "train_h"):
        d.mkdir(parents=True, exist_ok=True)
    seen, made, st, samples = set(), [], Counter(), []
    for vid, frame, b in fps:
        D = RF / vid / "labeled"; ip = D / "images" / f"{frame}.jpg"
        if not ip.exists():
            continue
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        x0 = int(min(max(0, cx - CW / 2), 1920 - CW)); y0 = int(min(max(0, cy - CH / 2), 1080 - CH))
        x0, y0 = 40 * round(x0 / 40), 40 * round(y0 / 40)                       # 근처 창은 하나로
        key = (vid, frame, x0, y0)
        if key in seen:
            continue
        seen.add(key)
        img = cv2.imread(str(ip)); bx = read_yolo(D / "labels" / f"{frame}.txt", 1920, 1080)
        crop, rows = window(img, bx, x0, y0)
        stem = f"h_{vid}_{frame}_{x0}x{y0}"; made.append((stem, crop, rows, vid))
        st["창"] += 1; st["음성 창" if not rows else "사람 있는 창"] += 1; st[f"장소 {'A' if vid == '984e309a' else 'B'}"] += 1
        if len(made) >= cap:
            break
    src = [l.strip() for l in open(L / "train_v12_f91.txt") if l.strip()]
    v12_neg = 574                                                                # train_v12_f91 음성 (11-24 셈)
    neg_room = int(neg_frac_max * (len(src) + len(made)) - v12_neg)
    pos = [m for m in made if m[2]]; neg = [m for m in made if not m[2]][:max(0, neg_room)]
    paths = []
    for stem, crop, rows, vid in pos + neg:
        ip = OUT / "images" / "train_h" / f"{stem}.jpg"; cv2.imwrite(str(ip), crop, [cv2.IMWRITE_JPEG_QUALITY, 95])
        (OUT / "labels" / "train_h" / f"{stem}.txt").write_text("\n".join(rows) + ("\n" if rows else ""))
        paths.append(str(ip))
        if len(samples) < 8 and rng.random() < 0.05:
            samples.append(cv2.resize(crop, (640, 360)))
    st["쓴 창"] = len(paths); st["쓴 음성 창"] = len(neg)
    for base, tag in (("train_v12_f91", "h_f91"), ("train_v12_f92", "h_f92"), ("train_d1_f91", "dh_f91")):
        lst = [l.strip() for l in open(L / f"{base}.txt") if l.strip()]
        rep = 2 if base.startswith("train_v12") else 1                           # 오답노트 판은 2번 (고유 창 ≈ 2.3 % 뿐) · D1+H 는 음성 7 % 라 1번
        (L / f"train_{tag}.txt").write_text("\n".join(lst + paths * rep) + "\n")
        (BASE / "configs" / f"data_{tag}.yaml").write_text(
            f"# {tag} (11-25 H 오답노트) — {base} + 실기체 헛탐지 중심 창 {len(paths)} × {rep} (음성 {len(neg)}) · val = val_v12\n"
            f"train: {L}/train_{tag}.txt\nval: {L}/val_v12.txt\nnc: 1\nnames: ['person']\n")
        st[f"{tag} 목록"] = len(lst) + len(paths) * rep
    json.dump(dict(st), open(BASE / "metrics" / "h_data_stats.json", "w"), ensure_ascii=False, indent=1)
    if samples:
        while len(samples) % 4:
            samples.append(np.zeros_like(samples[0]))
        cv2.imwrite(str(BASE / "logs" / "h_check.jpg"), np.vstack([np.hstack(samples[i:i + 4]) for i in range(0, len(samples), 4)]))
    print(dict(st))


if __name__ == "__main__":
    main()
