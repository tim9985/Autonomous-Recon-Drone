"""
make_pack_cp1.py — capstone1_project (seonghun 브랜치 d6d5de7) 비전 worker 규격 그대로 모델 꾸러미 (11-25)

  규격 (server/app/vision_ingest.py load_detector · real_vision_worker.py active_detector · db/init-release.sh)
    data/models/active.json            {"name", "model_config_id"(UUID · DB 승인 MODEL 행), "conf", "upload_crops"}
    data/models/<name>/best.pt         sha256 = model.json sha256 = DB payload artifact_sha256
    data/models/<name>/model.json      name · sha256 · environment(REAL|SIM = INGEST_ENVIRONMENT) · posture_sha256 · (engine 은 GPU 전용이라 넣지 않음)
    data/models/<name>/posture.json    sha256 = DB payload posture_sha256
    DB drone.config_version 행        config_id,MODEL,<version>,model-artifact/1.0,payload,content_hash(=canonical sha256),APPROVED,validation_report
  출력  <out>/models_REAL · models_SIM (그대로 data/models 에 복사) · db/config_rows.csv (config.csv 꼴) · db/add_models.sql
실행  python make_pack_cp1.py <out> <active 이름> <모델 이름> [...] --posture=<posture.json> --report=<판정 json>
"""
import csv, hashlib, io, json, shutil, sys, uuid
from pathlib import Path

RUNS = Path(__file__).resolve().parents[3] / "runs_person"
canon = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False, default=str)
sha = lambda b: hashlib.sha256(b).hexdigest()
APPROVER = "00000000-0000-5000-8000-000000000001"     # init-release.sh 와 같은 승인 주체


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; opt = {a[2:].split("=", 1)[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--")}
    out, active, names = Path(args[0]), args[1], args[2:]
    posture = Path(opt["posture"]).read_bytes(); psha = sha(posture)
    report = json.loads(Path(opt["report"]).read_text()) if opt.get("report") else {}
    rows = []
    for env in opt.get("envs", "REAL").split(","):            # 기본 REAL 만 (11-25 · 시뮬 안 씀)
        M = out / f"models_{env}"; M.mkdir(parents=True, exist_ok=True)
        ids = {}
        for n in names:
            d = M / n; d.mkdir(exist_ok=True)
            w = (RUNS / n / "weights" / "best.pt").read_bytes(); (d / "best.pt").write_bytes(w); (d / "posture.json").write_bytes(posture)
            h = sha(w)
            (d / "model.json").write_text(json.dumps({"name": n, "sha256": h, "framework": "ultralytics 8.4.102 · YOLO11m",
                "pipeline_version": "vision_worker 1.2 (타일 4장 · NMS 0.6 + 경계 잘린 박스 지우기 · conf 0.20)", "environment": env,
                "ap50": report.get("ap50", {}).get(n, {}), "posture_sha256": psha,
                "note": "TensorRT 엔진 없음 — VISION_TRT=0 (PyTorch FP16) · 새 GPU 에서 엔진을 만들면 engine {file, sha256} 추가 + DB engine_sha256"}, ensure_ascii=False, indent=1))
            payload = {"name": n, "environment": env, "artifact_ready": True, "artifact_sha256": h, "posture_sha256": psha,
                       "pipeline_version": "vision-worker/1.2", "runtime_backend": "pytorch_fp16", "physical_validated": False}
            cid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"capstone/model/{n}/{env}/pytorch_fp16/{h}")); ids[n] = cid
            vr = {"모델": n, "백엔드": "pytorch_fp16", "환경": env, **report.get("report", {}).get(n, {})}
            rows.append([cid, "MODEL", f"{n}_{env}_GPU_fp16", "model-artifact/1.0", canon(payload), sha(canon(payload).encode()), "APPROVED", canon(vr)])
        for extra in ("color_siglip2", "verify_v14"):          # SigLIP 색 (rt_color · VISION_COLOR_PACK) · 1.4 2차 검증 (VISION_VERIFY_PACK) — 해시는 각 폴더 json
            src = RUNS / "_pack_v12w_real" / extra
            if src.is_dir():
                shutil.copytree(src, M / extra, dirs_exist_ok=True)
        (M / "active.json").write_text(json.dumps({"name": active, "model_config_id": ids[active], "conf": 0.2, "upload_crops": False}, ensure_ascii=False, indent=2))
    D = out / "db"; D.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(rows); (D / "config_rows.csv").write_text(buf.getvalue())
    q = lambda s: "'" + s.replace("'", "''") + "'"
    sql = ["-- capstone1_project 규격 · drone.config_version 에 MODEL 설정 추가 (이미 있으면 건너뜀)", "BEGIN;"]
    for r in rows:
        sql.append("INSERT INTO drone.config_version(config_id,kind,version,schema_version,payload,content_hash,status,validation_report,approved_by,approved_at) "
                   f"VALUES ({q(r[0])}::uuid,{q(r[1])},{q(r[2])},{q(r[3])},{q(r[4])}::jsonb,{q(r[5])},{q(r[6])},{q(r[7])}::jsonb,{q(APPROVER)}::uuid,now()) ON CONFLICT DO NOTHING;")
    sql.append("COMMIT;"); (D / "add_models.sql").write_text("\n".join(sql) + "\n")
    print(json.dumps({"active": active, "rows": [(r[0], r[2]) for r in rows]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
