"""
fo_real_flight.py — 11-24 실기체 데이터를 FiftyOne 에 올림 (사람 박스 정답 · 무시 영역 · 모델 추론)

  real/C_eval   data/test_real_c (학습 · 문턱에 안 쓴 실기체 평가셋 120장 · 보강한 정답 · 무시 영역 · 장소 pg2 운동장 2차 · dg1 · dg2 디관앞)
  real/A_train  data/real_flight/1124/984e309a/labeled (운동장 1차 · 학습 라벨 530장 · 애매 영역은 평균색으로 가린 이미지)
  real/B_dusk   해질녘 코트 3편 labeled (사람 없음 · 402장)
  추론  모델마다 필드 pred_<모델> (운용과 같은 4조각 · 경계 합치기 · 확신 ≥ 0.05 · confidence 로 거를 수 있음)
실행  /home/se/miniconda3/envs/drone/bin/python fo_real_flight.py [모델 ...]   (기본 v12_f91_swa15 d1_f91_swa15 h_f91_swa15 h_f92_swa15)
"""
import json, sys
from pathlib import Path

import cv2, numpy as np
import fiftyone as fo

BASE = Path(__file__).resolve().parent; sys.path.insert(0, str(BASE))
from tile_merge import edge_merge, TILES, TW, TH  # noqa: E402

RF = BASE / "data" / "real_flight" / "1124"
PLACE = {"pg2": "운동장 2차 (11-23 · 학습 A 와 같은 장소)", "dg1": "디관앞 1 (11-24)", "dg2": "디관앞 2 (11-24)"}


def yolo_dets(lp, label="person"):
    out = []
    if lp.exists():
        for l in lp.read_text().split("\n"):
            v = l.split()
            if len(v) >= 5:
                cx, cy, w, h = (float(z) for z in v[1:5]); out.append(fo.Detection(label=label, bounding_box=[cx - w / 2, cy - h / 2, w, h]))
    return fo.Detections(detections=out)


def detect(model, img, conf=0.05):
    tiles = [img[y:y + TH, x:x + TW] for x, y in TILES]
    res = model.predict(tiles, imgsz=1280, conf=conf, batch=4, half=True, verbose=False)
    b, c, t = [], [], []
    for k, ((ox, oy), r) in enumerate(zip(TILES, res)):
        if len(r.boxes):
            b.append(r.boxes.xyxy.cpu().numpy() + np.array([ox, oy, ox, oy])); c.append(r.boxes.conf.cpu().numpy()); t.append(np.full(len(r.boxes), k))
    if not b:
        return np.zeros((0, 4)), np.zeros(0)
    b, c, t = np.concatenate(b), np.concatenate(c), np.concatenate(t)
    keep = cv2.dnn.NMSBoxes([[float(a), float(q), float(e - a), float(f - q)] for a, q, e, f in b], c.tolist(), conf, 0.6)
    keep = np.array(keep).ravel().astype(int); return edge_merge(b[keep], c[keep], t[keep], 1920, 1080)


def to_fo(boxes, confs):
    return fo.Detections(detections=[fo.Detection(label="person", bounding_box=[b[0] / 1920, b[1] / 1080, (b[2] - b[0]) / 1920, (b[3] - b[1]) / 1080], confidence=float(c))
                                     for b, c in zip(boxes, confs)])


def build(name, items, desc, models):
    if name in fo.list_datasets():
        fo.delete_dataset(name)
    ds = fo.Dataset(name, persistent=True); ds.info = {"설명": desc}; samples = []
    for it in items:
        s = fo.Sample(filepath=str(it["img"]), tags=it.get("tags", []))
        s["ground_truth"] = yolo_dets(it["lab"])
        if it.get("ignore"):
            s["ignore"] = fo.Detections(detections=[fo.Detection(label="ignore", bounding_box=[b[0] / 1920, b[1] / 1080, (b[2] - b[0]) / 1920, (b[3] - b[1]) / 1080]) for b in it["ignore"]])
        for k, v in it.get("fields", {}).items():
            s[k] = v
        samples.append(s)
    ds.add_samples(samples); ds.compute_metadata()
    from ultralytics import YOLO
    for m in models:
        w = BASE / "runs_person" / m / "weights" / "best.pt"
        if not w.exists():
            print("없음", m); continue
        mdl = YOLO(str(w))
        for s in ds.iter_samples(autosave=True):
            s[f"pred_{m}"] = to_fo(*detect(mdl, cv2.imread(s.filepath)))
        print(name, m, "추론 끝", flush=True)
    return ds


def main(models):
    TE = BASE / "data" / "test_real_c"; ig = json.load(open(TE / "ignore.json")).get("boxes", {})
    C = []
    for p in sorted((TE / "images").glob("*.jpg")):
        fid = p.stem.split("_")[1]
        C.append({"img": p, "lab": TE / "labels" / f"{p.stem}.txt", "ignore": ig.get(p.stem), "tags": [fid], "fields": {"place": PLACE.get(fid, fid)}})
    ds = build("real/C_eval", C, "실기체 평가셋 (학습 · 문턱에 안 씀) · 정답 = v12 · GDINO · 추적 보간 후보 + 모델 4개 후보를 Claude 가 눈으로 판정 (사람 검수 전) · 무시 = 애매", models)
    # 평가 (IoU 0.5 · 확신 ≥ 0.20 만) — 모델마다 eval 키
    for m in models:
        f = f"pred_{m}"
        if f in ds.get_field_schema():
            v = ds.filter_labels(f, fo.ViewField("confidence") >= 0.20, only_matches=False)
            v.evaluate_detections(f, gt_field="ground_truth", eval_key=f"ev_{m.replace('_swa15', '').replace('_', '')}", iou=0.5)
    A = [{"img": p, "lab": RF / "984e309a" / "labeled" / "labels" / f"{p.stem}.txt", "tags": ["A", "운동장1차"]}
         for p in sorted((RF / "984e309a" / "labeled" / "images").glob("*.jpg"))]
    build("real/A_train", A, "실기체 학습 라벨 운동장 1차 (11-23) · 모델 + 추적 + Claude 눈 판정 · 누운 사람 몸 전체 보정 · 애매 = 평균색 가림 (D1 · H 학습에 씀)", models[:1])
    B = [{"img": p, "lab": RF / v / "labeled" / "labels" / f"{p.stem}.txt", "tags": ["B", "해질녘", v]}
         for v in ("52a4b1da", "c0378983", "9b0b75fa") for p in sorted((RF / v / "labeled" / "images").glob("*.jpg"))]
    build("real/B_dusk", B, "해질녘 코트 3편 (11-24) · 사람 없음 (후보 전부 눈으로 판정) · D1 은 52a4b1da 만 음성으로 씀", models[:1])
    print("끝", fo.list_datasets()[-5:])


if __name__ == "__main__":
    main(sys.argv[1:] or ["v12_f91_swa15", "d1_f91_swa15", "h_f91_swa15", "h_f92_swa15"])
