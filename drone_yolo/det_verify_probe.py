"""
det_verify_probe.py — 11-25 F 탐지 2차 확인 후보 비교 (판정 기준 = obsidian `_학습 큐` 「11-25 F」)

  입력  data/raw/det_verify/<셋>.pkl (det_verify_data.py · 배포 v12_f91_swa15 박스 · 사람 1 / 아님 0 · 둘레 크롭)
  후보  F1 Qwen3-VL-4B · F2 Qwen3-VL-2B (빨간 네모 안이 사람인가 예/아니오 → P(예))
        F3 Grounding DINO base · F4 OWLv2 base (크롭 키워 person 재탐지 → 박스와 겹치는 최고 점수)
        F5 SigLIP 2 so400m 제로샷 (사람 문장 5 vs 물체 문장 16 · 현장 물체 추가) · F6 RT-DETR-L (우리) 크롭 재탐지
  문턱  개발셋 A 에서 사람 잃음 ≤ 1 % 인 가장 높은 문턱 → 다른 셋에 그대로
  출력  metrics/det_verify_probe.json (셋마다 AUROC · 헛 지움 % · 사람 잃음 % · ms/후보 · GPU GB) · 점수 캐시 data/raw/det_verify/score_<후보>_<셋>.npy
실행  /home/se/venvs/state/bin/python det_verify_probe.py [F1 F2 …]
"""
import json, pickle, sys, time
from pathlib import Path

import cv2, numpy as np
import torch
from PIL import Image

BASE = Path(__file__).resolve().parent
DV = BASE.parent / "data" / "raw" / "det_verify"
SETS = ["A", "C", "SAR", "AUAIR", "OBL", "V2", "KR"]
PERSON = ["an aerial photo of a person", "a person lying on the ground seen from above", "a person sitting on the ground",
          "a person standing or walking", "a person partly hidden by bushes or trees"]
OBJECT = ["a white plastic chair", "a chair with clothes on it", "a backpack", "a bag on the grass", "a pile of clothes",
          "a car", "a traffic cone", "a rock", "a tree", "grass", "a cardboard box", "a road sign", "a cart",
          "a fence post", "white line markings on a sports field", "a soccer goal net"]


def iou1(a, B):
    if not len(B):
        return np.zeros(0)
    B = np.asarray(B, float).reshape(-1, 4)
    x1 = np.maximum(a[0], B[:, 0]); y1 = np.maximum(a[1], B[:, 1]); x2 = np.minimum(a[2], B[:, 2]); y2 = np.minimum(a[3], B[:, 3])
    i = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (B[:, 2] - B[:, 0]) * (B[:, 3] - B[:, 1]) - i + 1e-9)


def upscale(it, side=448):
    c = it["crop"]; s = side / max(c.shape[:2]); s = max(1.0, s)
    big = cv2.resize(c, (int(c.shape[1] * s), int(c.shape[0] * s)), interpolation=cv2.INTER_CUBIC)
    return big, np.array(it["box_in_crop"]) * s


def best_overlap(boxes, scores, b):
    if not len(boxes):
        return 0.0
    o = iou1(b, boxes); cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    ins = (boxes[:, 0] <= cx) & (cx <= boxes[:, 2]) & (boxes[:, 1] <= cy) & (cy <= boxes[:, 3])
    ok = (o >= 0.3) | ins
    return float(scores[ok].max()) if ok.any() else 0.0


class VLM:
    def __init__(self, repo):
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.p = AutoProcessor.from_pretrained(repo); self.p.tokenizer.padding_side = "left"
        self.m = AutoModelForImageTextToText.from_pretrained(repo, dtype=torch.float16).cuda().eval()
        tok = self.p.tokenizer; self.y = [tok.encode(w, add_special_tokens=False)[0] for w in ("yes", "Yes")]; self.n = [tok.encode(w, add_special_tokens=False)[0] for w in ("no", "No")]

    @torch.no_grad()
    def __call__(self, items, bs=8):
        out = []
        for i in range(0, len(items), bs):
            ims, txt = [], []
            for it in items[i:i + bs]:
                big, b = upscale(it, 336); b = b.astype(int); im = big.copy()
                cv2.rectangle(im, (b[0] - 2, b[1] - 2), (b[2] + 2, b[3] + 2), (0, 0, 255), 2)
                ims.append(Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)))
                msg = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text":
                       "This is a drone image. Is the object inside the red box a real human person (standing, walking, sitting, or lying down)? "
                       "Answer only yes or no."}]}]
                txt.append(self.p.apply_chat_template(msg, add_generation_prompt=True))
            inp = self.p(text=txt, images=ims, return_tensors="pt", padding=True).to("cuda")
            lg = self.m(**inp).logits[:, -1].float()
            y = torch.logsumexp(lg[:, self.y], 1); n = torch.logsumexp(lg[:, self.n], 1)
            out += torch.sigmoid(y - n).cpu().tolist()
        return np.array(out)


class OpenDet:
    def __init__(self, kind):
        from transformers import AutoProcessor
        self.kind = kind
        if kind == "gdino":
            from transformers import AutoModelForZeroShotObjectDetection as M
            repo = "IDEA-Research/grounding-dino-base"
        else:
            from transformers import Owlv2ForObjectDetection as M
            repo = "google/owlv2-base-patch16-ensemble"
        self.p = AutoProcessor.from_pretrained(repo); self.m = M.from_pretrained(repo, dtype=torch.float16).cuda().eval()

    @torch.no_grad()
    def __call__(self, items):
        out = []
        for it in items:
            big, b = upscale(it, 448); im = Image.fromarray(cv2.cvtColor(big, cv2.COLOR_BGR2RGB))
            if self.kind == "gdino":
                inp = self.p(images=im, text="person.", return_tensors="pt").to("cuda"); inp["pixel_values"] = inp["pixel_values"].half()
                r = self.p.post_process_grounded_object_detection(self.m(**inp), inp.input_ids, threshold=0.05, text_threshold=0.05, target_sizes=[big.shape[:2]])[0]
            else:
                inp = self.p(text=[["a photo of a person"]], images=im, return_tensors="pt").to("cuda"); inp["pixel_values"] = inp["pixel_values"].half()
                r = self.p.post_process_grounded_object_detection(self.m(**inp), threshold=0.01, target_sizes=[(max(big.shape[:2]),) * 2])[0]
            out.append(best_overlap(r["boxes"].float().cpu().numpy(), r["scores"].float().cpu().numpy(), b))
        return np.array(out)


def _feat(o):
    return (o if torch.is_tensor(o) else o.pooler_output).float()


class SigZS:
    def __init__(self):
        from transformers import AutoModel, AutoProcessor
        repo = "google/siglip2-so400m-patch16-256"; self.p = AutoProcessor.from_pretrained(repo)
        self.m = AutoModel.from_pretrained(repo, dtype=torch.float16).cuda().eval()
        t = self.p(text=PERSON + OBJECT, padding="max_length", max_length=64, return_tensors="pt").to("cuda")
        with torch.no_grad():
            self.tf = torch.nn.functional.normalize(_feat(self.m.get_text_features(**t)), dim=-1)

    @torch.no_grad()
    def __call__(self, items, bs=64):
        out = []
        for i in range(0, len(items), bs):
            ims = []
            for it in items[i:i + bs]:
                x1, y1, x2, y2 = it["box_in_crop"]; w, h = x2 - x1, y2 - y1; c = it["crop"]
                cr = c[int(max(0, y1 - .2 * h)):int(y2 + .2 * h), int(max(0, x1 - .2 * w)):int(x2 + .2 * w)]
                ims.append(Image.fromarray(cv2.cvtColor(cr if cr.size else c, cv2.COLOR_BGR2RGB)))
            inp = self.p(images=ims, return_tensors="pt").to("cuda"); inp["pixel_values"] = inp["pixel_values"].half()
            f = torch.nn.functional.normalize(_feat(self.m.get_image_features(**inp)), dim=-1)
            pr = (f @ self.tf.T * self.m.logit_scale.exp().float()).softmax(-1)
            out += pr[:, :len(PERSON)].sum(1).cpu().tolist()
        return np.array(out)


class RTD:
    def __init__(self):
        from ultralytics import RTDETR
        self.m = RTDETR(str(BASE / "runs_person" / "rtd_v12_f91_swa15" / "weights" / "best.pt"))

    def __call__(self, items):
        out = []
        for it in items:
            big, b = upscale(it, 448)
            r = self.m.predict(big, imgsz=640, conf=0.01, half=True, verbose=False)[0]
            out.append(best_overlap(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy(), b))
        return np.array(out)


MAKE = {"F1": lambda: VLM("Qwen/Qwen3-VL-4B-Instruct"), "F2": lambda: VLM("Qwen/Qwen3-VL-2B-Instruct"), "F3": lambda: OpenDet("gdino"),
        "F4": lambda: OpenDet("owl"), "F5": SigZS, "F6": RTD}


def auroc(y, s):
    from scipy.stats import rankdata
    y = np.asarray(y, bool); r = rankdata(s); n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None


def main():
    cands = [a for a in sys.argv[1:] if a in MAKE] or list(MAKE)
    out_p = BASE / "metrics" / "det_verify_probe.json"; res = json.load(open(out_p)) if out_p.exists() else {}
    data = {s: pickle.load(open(DV / f"{s}.pkl", "rb")) for s in SETS if (DV / f"{s}.pkl").exists()}
    for k in cands:
        torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats(); base = torch.cuda.memory_allocated()
        mdl = MAKE[k](); sc = {}; t_all = n_all = 0
        for s, items in data.items():
            f = DV / f"score_{k}_{s}.npy"
            if f.exists():
                sc[s] = np.load(f); continue
            t0 = time.time(); sc[s] = mdl(items); torch.cuda.synchronize(); t_all += time.time() - t0; n_all += len(items); np.save(f, sc[s])
        gb = round((torch.cuda.max_memory_allocated() - base) / 1e9, 2)
        yA = np.array([it["label"] for it in data["A"]]); sA = sc["A"]
        ts = np.unique(sA); tau = 0.0
        for t in np.sort(ts):
            if (sA[yA == 1] < t).mean() <= 0.01:
                tau = float(t)
        r = {"문턱 (A)": round(tau, 4), "ms/후보": round(1000 * t_all / max(1, n_all), 1) if n_all else res.get(k, {}).get("ms/후보"), "GPU GB": gb if n_all else res.get(k, {}).get("GPU GB")}
        for s, items in data.items():
            y = np.array([it["label"] for it in items]); v = sc[s]
            r[s] = {"사람": int(y.sum()), "아님": int((1 - y).sum()), "AUROC": None if auroc(y, v) is None else round(auroc(y, v), 3),
                    "헛 지움 %": round(100 * float((v[y == 0] < tau).mean()), 1) if (y == 0).any() else None,
                    "사람 잃음 %": round(100 * float((v[y == 1] < tau).mean()), 2) if (y == 1).any() else None}
        res[k] = r; json.dump(res, open(out_p, "w"), ensure_ascii=False, indent=1)
        print(k, json.dumps(r, ensure_ascii=False), flush=True)
        del mdl


if __name__ == "__main__":
    main()
