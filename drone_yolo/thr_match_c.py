"""
thr_match_c.py — 실기체 C 「같은 재현율 맞춤」 비교 (11-27)
  v12_f91_swa15 @0.20 재현율에 맞춘 문턱에서 모델마다 헛탐지 (전체 건/장 · 빈 장면 건/장)
  예측 = FiftyOne real/C_eval 의 pred_<모델> (4조각 · 경계 합치기 · 확신 ≥ 0.05) · 무시 영역 IoA ≥ 0.5 는 뺌 · IoU 0.5 탐욕 짝
  영상 블록 부트스트랩 (10장 묶음 · 1000회) 로 v12 와의 헛탐지 차 95 % 구간
실행  python thr_match_c.py [모델 ...]  → metrics/thr_match_c.json
"""
import json, sys
import numpy as np, fiftyone as fo
from ultralytics import YOLO
sys.path.insert(0, '.')
from fo_real_flight import detect, to_fo
import cv2

def iou(a, B):
    x1=np.maximum(a[0],B[:,0]);y1=np.maximum(a[1],B[:,1]);x2=np.minimum(a[2],B[:,2]);y2=np.minimum(a[3],B[:,3])
    i=np.clip(x2-x1,0,None)*np.clip(y2-y1,0,None); return i/((a[2]-a[0])*(a[3]-a[1])+(B[:,2]-B[:,0])*(B[:,3]-B[:,1])-i+1e-9)
def ioa(a,B):
    x1=np.maximum(a[0],B[:,0]);y1=np.maximum(a[1],B[:,1]);x2=np.minimum(a[2],B[:,2]);y2=np.minimum(a[3],B[:,3])
    return np.clip(x2-x1,0,None)*np.clip(y2-y1,0,None)/((a[2]-a[0])*(a[3]-a[1])+1e-9)
xy=lambda d:np.array([[b[0],b[1],b[0]+b[2],b[1]+b[3]] for b in (x.bounding_box for x in d)]).reshape(-1,4)

ds=fo.load_dataset("real/C_eval"); models=sys.argv[1:] or ["v12_f91_swa15","d1_f91_swa15","d1_f92_swa15","h_f91_swa15","h_f92_swa15","dh_f91_swa15"]
for m in models:                                  # 없는 추론은 지금 채움
    if f"pred_{m}" not in ds.get_field_schema():
        mdl=YOLO(f"runs_person/{m}/weights/best.pt")
        for s in ds.iter_samples(autosave=True): s[f"pred_{m}"]=to_fo(*detect(mdl,cv2.imread(s.filepath)))
S=list(ds.sort_by("filepath")); G=[xy(s.ground_truth.detections) for s in S]
I=[xy(s.ignore.detections) if s.ignore else np.zeros((0,4)) for s in S]
# 장마다 (확신, 맞음) 목록 — 문턱을 바꿔도 짝은 확신 순 탐욕이라 문턱마다 다시 짝지음
def per_img(m, thr):
    tp=np.zeros(len(S));fp=np.zeros(len(S))
    for k,s in enumerate(S):
        d=[x for x in s[f"pred_{m}"].detections if x.confidence>=thr]; d.sort(key=lambda x:-x.confidence)
        g=G[k]; used=np.zeros(len(g),bool)
        for b in xy(d):
            if len(g):
                o=iou(b,g); o[used]=0; j=o.argmax()
                if o[j]>=0.5: used[j]=True; tp[k]+=1; continue
            if len(I[k]) and (ioa(b,I[k])>=0.5).any(): continue
            fp[k]+=1
    return tp,fp
ng=np.array([len(g) for g in G]); empty=ng==0
rng=np.random.default_rng(0); blocks=[np.arange(i,min(i+10,len(S))) for i in range(0,len(S),10)]
BS=[np.concatenate([blocks[i] for i in rng.integers(0,len(blocks),len(blocks))]) for _ in range(1000)]
ref_tp,ref_fp=per_img("v12_f91_swa15",0.20); R0=ref_tp.sum()/ng.sum()
out={"기준":{"모델":"v12_f91_swa15","문턱":0.20,"재현율":round(R0,4),"헛/장":round(ref_fp.mean(),3),"빈 장 헛/장":round(ref_fp[empty].mean(),3),"정답":int(ng.sum()),"장":len(S),"빈 장":int(empty.sum())}}
for m in models[1:]:
    best=None
    for thr in np.round(np.arange(0.05,0.31,0.01),2):
        tp,fp=per_img(m,thr)
        if tp.sum()/ng.sum()>=R0: best=(thr,tp,fp)
    r={}
    for name,(thr,tp,fp) in {"0.20":(0.20,)+per_img(m,0.20),"맞춤":best}.items() if best else {"0.20":(0.20,)+per_img(m,0.20)}.items():
        d=[fp[b].mean()-ref_fp[b].mean() for b in BS]
        r[name]={"문턱":float(thr),"재현율":round(tp.sum()/ng.sum(),4),"헛/장":round(fp.mean(),3),"빈 장 헛/장":round(fp[empty].mean(),3),
                 "헛 차 (v12 대비) 95%":[round(float(np.percentile(d,2.5)),3),round(float(np.percentile(d,97.5)),3)]}
    if not best: r["맞춤"]="0.05 까지 내려도 v12 재현율에 못 미침"
    out[m]=r; print(m,json.dumps(r,ensure_ascii=False))
print(json.dumps(out["기준"],ensure_ascii=False))
json.dump(out,open("metrics/thr_match_c.json","w"),ensure_ascii=False,indent=1)
