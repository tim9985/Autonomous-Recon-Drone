"""
make_final_pr.py — 최종발표 「비전 성능 지표」 정밀도-재현율 (AP) 곡선 (11-28)
  모델 v12_f91_swa15 (배포) · 평가셋 5개 (eval_test_v2.py 가 저장한 runs_person/<모델>/eval_<tag>.npz · s 확신 · t 맞음 · ngt)
  운용 문턱 0.20 지점 표시 · 출력 발표자료/최종발표/비전_추가/AP곡선_v12_f91_swa15.png
"""
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
B = Path(__file__).resolve().parent; T = B.parent / "발표자료" / "_도구"
for f in ("NanumGothic.ttf", "NanumGothicBold.ttf"): fm.fontManager.addfont(str(T / f))
plt.rcParams.update({"font.family": "NanumGothic", "axes.unicode_minus": False, "font.size": 17, "axes.labelsize": 19, "xtick.labelsize": 16, "ytick.labelsize": 16})
M = "v12_f91_swa15"
SETS = [("test_real_c3_edge_ign", "실기체 · 새 장소 포함 (11-24)", "#2a78d6"),
        ("test_real_d_edge_ign", "실기체 · 해질녘 (11-27 · 참고)", "#eb6834"),
        ("test_kr_edge", "한국 수직 (AI-Hub)", "#1baf7a"),
        ("test_v2_edge_ign", "숲 (WiSARD)", "#eda100"),
        ("test_obl", "비스듬 (Okutama)", "#6250d6")]
fig, ax = plt.subplots(figsize=(12, 8.5), dpi=200); fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
rows = []
for tag, name, c in SETS:
    d = np.load(B / "runs_person" / M / f"eval_{tag}.npz", allow_pickle=True)
    s, t, n = d["s"], d["t"].astype(bool), int(d["ngt"].sum())
    o = np.argsort(-s); s, t = s[o], t[o]; tp = np.cumsum(t); fp = np.cumsum(~t)
    R, P = tp / n, tp / np.maximum(tp + fp, 1)
    Pe = np.maximum.accumulate(P[::-1])[::-1]                                  # 보간 정밀도 (AP 계산과 같은 꼴)
    rr = np.linspace(0, 1, 101); ap = np.mean([Pe[R >= r].max() if (R >= r).any() else 0 for r in rr])
    ax.plot(R, Pe, color=c, lw=3, label=f"{name}  AP50 {ap:.3f}")
    k = (s >= 0.20).sum() - 1
    ax.plot(R[k], Pe[k], "o", ms=12, color=c, mec="#fcfcfb", mew=2, zorder=5)
    rows.append((name, ap, R[k], P[k]))
ax.plot([], [], "o", color="#52514e", ms=8, label="운용 문턱 0.20 지점")
ax.set(xlim=(0, 1), ylim=(0, 1.02), xlabel="재현율 (찾은 사람 / 전체 사람)", ylabel="정밀도 (맞은 박스 / 낸 박스)")
ax.set_title("사람 탐지 정밀도-재현율 곡선 (배포 모델 · IoU 0.5)", fontsize=21, loc="left", color="#0b0b0b")
ax.grid(color="#e4e3df", lw=0.8); [sp.set_visible(False) for k2, sp in ax.spines.items() if k2 in ("top", "right")]
ax.legend(loc="lower left", frameon=False, fontsize=16)
out = B.parent / "발표자료" / "최종발표" / "비전_추가"; out.mkdir(parents=True, exist_ok=True)
fig.tight_layout(); fig.savefig(out / f"AP곡선_{M}.png", facecolor=fig.get_facecolor())
for r in rows: print(f"{r[0]:28s} AP50 {r[1]:.3f} · @0.20 재현율 {r[2]:.3f} · 정밀도 {r[3]:.3f}")

# ── 한 장 더: 장소 분리 평가셋 3종 (비스듬 · 숲 · 한국) 평균 곡선 ──
grid = np.linspace(0, 1, 101); curves = []; ops = []
for tag in ("test_obl", "test_v2_edge_ign", "test_kr_edge"):
    d = np.load(B / "runs_person" / M / f"eval_{tag}.npz", allow_pickle=True)
    s, t, n = d["s"], d["t"].astype(bool), int(d["ngt"].sum())
    o = np.argsort(-s); s, t = s[o], t[o]; tp = np.cumsum(t); fp = np.cumsum(~t); R, P = tp / n, tp / np.maximum(tp + fp, 1)
    Pe = np.maximum.accumulate(P[::-1])[::-1]
    curves.append([Pe[R >= r].max() if (R >= r).any() else 0 for r in grid])
    k = (s >= 0.20).sum() - 1; ops.append((R[k], P[k]))
mean = np.mean(curves, 0); mAP = mean.mean(); oR, oP = np.mean(ops, 0)
fig, ax = plt.subplots(figsize=(12, 8.5), dpi=200); fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
ax.fill_between(grid, 0, mean, color="#2a78d6", alpha=0.10, lw=0)
ax.plot(grid, mean, color="#2a78d6", lw=3.5)
ax.text(0.04, 0.12, f"평균 AP50  {mAP:.3f}", fontsize=34, fontweight="bold", color="#0b0b0b", transform=ax.transAxes)
ax.text(0.04, 0.215, f"운용 문턱 0.20 에서 평균 재현율 {oR:.2f} · 정밀도 {oP:.2f}", fontsize=17, color="#0b0b0b", transform=ax.transAxes)
ax.text(0.04, 0.05, "비스듬 (Okutama) · 숲 (WiSARD) · 한국 (AI-Hub) — 학습에 안 쓴 장소 3곳 평균", fontsize=15, color="#52514e", transform=ax.transAxes)
ax.set(xlim=(0, 1), ylim=(0, 1.02), xlabel="재현율 (찾은 사람 / 전체 사람)", ylabel="정밀도 (맞은 박스 / 낸 박스)")
ax.set_title("사람 탐지 정밀도-재현율 곡선 — 평가셋 3종 평균 (IoU 0.5)", fontsize=21, loc="left", color="#0b0b0b")
ax.grid(color="#e4e3df", lw=0.8); [sp.set_visible(False) for k2, sp in ax.spines.items() if k2 in ("top", "right")]
fig.tight_layout(); fig.savefig(out / f"AP곡선_평가셋3종평균_{M}.png", facecolor=fig.get_facecolor())
print(f"3종 평균 AP50 {mAP:.3f} · @0.20 재현율 {oR:.3f} 정밀도 {oP:.3f}")
