"""make_final_pr3.py — 최종발표 슬라이드용 AP 곡선 (평가셋 3종 · 축 이름 + 범례만 · 큰 글씨 · 굵은 선) (11-28)"""
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
B = Path(__file__).resolve().parent; T = B.parent / "발표자료" / "_도구"
fm.fontManager.addfont(str(T / "NanumGothicBold.ttf"))
plt.rcParams.update({"font.family": "NanumGothic", "font.weight": "bold", "axes.unicode_minus": False})
M = "v12_f91_swa15"
SETS = [("test_kr_edge", "한국 수직", "#1baf7a"), ("test_v2_edge_ign", "숲", "#eda100"), ("test_obl", "비스듬", "#6250d6")]
fig, ax = plt.subplots(figsize=(8, 6), dpi=250); bg = "#ffffff"; fig.patch.set_facecolor(bg); ax.set_facecolor(bg)
for tag, name, c in SETS:
    d = np.load(B / "runs_person" / M / f"eval_{tag}.npz", allow_pickle=True)
    s, t, n = d["s"], d["t"].astype(bool), int(d["ngt"].sum())
    o = np.argsort(-s); s = s[o]; t = t[o]; tp = np.cumsum(t); fp = np.cumsum(~t); R, P = tp / n, tp / np.maximum(tp + fp, 1)
    Pe = np.maximum.accumulate(P[::-1])[::-1]
    ap = np.mean([Pe[R >= r].max() if (R >= r).any() else 0 for r in np.linspace(0, 1, 101)])
    ax.plot(np.r_[0, R], np.r_[Pe[0], Pe], color=c, lw=4.5, solid_capstyle="round", label=f"{name}  AP50 {ap:.2f}")
    for th in (0.1, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        j = (s >= th).sum() - 1
        if j >= 0: ax.plot(R[j], Pe[j], 'o', ms=5.5, color=c, mec='white', mew=1, zorder=4)
    k = (s >= 0.20).sum() - 1; ax.plot(R[k], Pe[k], 'o', ms=11, color=c, mec='white', mew=2, zorder=5)
    ax.plot([R[-1], R[-1]], [Pe[-1], 0], color=c, lw=2.5, ls=(0, (2, 2)))   # 끝 = 모델이 더 찾지 못함 (나머지 재현율은 정밀도 0 으로 AP 에 들어감)
ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.03)
ax.set_xlabel("재현율", fontsize=15, labelpad=5); ax.set_ylabel("정밀도", fontsize=15, labelpad=5)
ax.set_xticks([0, .2, .4, .6, .8, 1]); ax.set_yticks([0, .2, .4, .6, .8, 1])
ax.tick_params(labelsize=12, width=2, length=6)
for k, sp in ax.spines.items():
    sp.set_visible(k in ("left", "bottom")); sp.set_linewidth(2.5)
ax.grid(color="#e6e6e6", lw=1.2)
ax.plot([], [], "o", ms=9, color="#555555", mec="white", label="운용 문턱 0.20")
ax.plot([], [], "o", ms=5.5, color="#555555", mec="white", label="문턱 0.1 간격 (0.1~0.9)")
ax.legend(loc="lower left", frameon=False, fontsize=12.5, handlelength=1.4, borderaxespad=0.3)
fig.tight_layout()
out = B.parent / "발표자료" / "최종발표" / "비전_추가" / "AP곡선_3종_슬라이드용.png"; fig.savefig(out, facecolor=bg); print(out)
