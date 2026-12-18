#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ab_determinism_probe.py —— 可控性/可复现判定探针（不自动开跑）

回答两个真问题：
  A. 数值可复现性：同 seed + 同提示 + 同参数，跑两次是否逐帧一致？
     —— 区分"工作流不稳"是否是非确定性 kernel 造成的。
  B. 输入敏感性：锁 seed，对比"动作链提示词" vs "仅风格提示词"，
     输出运动量/画面是否有实质差异？
     —— 区分"还是老样子"是否是模型对运动指令不敏感。

判定矩阵：
  A 不一致          -> 先修确定性，否则后续实验不可信
  A 一致 + B 差异大 -> 改提示词/控制手段有效，值得往下做
  A 一致 + B 差异小 -> 模型对输入不敏感，止损转确定性/平台

安全：默认 --dry-run 只打印计划，不连服务、不写素材。
      必须显式 --commit 且 ComfyUI 在线、配置齐全才提交。

本脚本与具体工程路径解耦。通过环境变量或 --config 指向你自己的配置：
  SHORTDRAMA_HOME  —— 工程根目录（含 shotlist / project.json）
  SHORTDRAMA_KIT   —— shortdrama-kit 目录（含 sdlib）
  PROBE_SHOT       —— 探针镜号（默认取配置中运动最敏感的镜）
用法：
  python ab_determinism_probe.py --dry-run
  python ab_determinism_probe.py --commit        # 需 ComfyUI 在线
"""
import argparse
import hashlib
import json
import os
import sys

HOME = os.environ.get("SHORTDRAMA_HOME", "")
KIT = os.environ.get("SHORTDRAMA_KIT", "")
W, H, FPS, STEPS = 1280, 720, 16, 20

PROMPT_MOTION = (
    "a hand lifts a white cloth and draws it back in one continuous sweep, "
    "the torso twisting with the effort, the cloth billowing then dropping flat"
)
PROMPT_STYLE_ONLY = (
    "a still figure beside a covered object in a dim interior at night"
)
TAIL = ", locked-off camera, no camera movement, hard practical light, deep shadow"


def load_project(cfg_path):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    return cfg


def find_shot(cfg, shot_no):
    jobs = cfg.get("jobs", [])
    if isinstance(jobs, dict):
        jobs = list(jobs.values())
    for j in jobs:
        if int(j.get("no", -1)) == int(shot_no):
            return j
    raise SystemExit("镜号 {} 未在工程中找到".format(shot_no))


def frame_hash(path):
    """逐帧灰度指纹，避免编码差异误判。需 PyAV。"""
    import av
    h = hashlib.sha256()
    with av.open(path) as src:
        for f in src.decode(src.streams.video[0]):
            h.update(f.to_ndarray(format="gray").tobytes())
    return h.hexdigest()


def motion_score(path):
    import av
    import numpy as np
    prev, ds = None, []
    with av.open(path) as src:
        for f in src.decode(src.streams.video[0]):
            g = f.to_ndarray(format="gray").astype(np.float32) / 255.0
            if prev is not None:
                ds.append(float(np.abs(g - prev).mean()))
            prev = g
    return float(np.mean(ds)) if ds else 0.0


def plan(shot_no, shot, seed):
    length = max(49, int(round(float(shot.get("dur_s", 3)) * FPS)))
    while (length - 1) % 4:
        length += 1
    img = os.path.basename(shot["in_frame"])
    neg = shot.get("negative_i2v", "")
    raw = [
        ("A1", seed, PROMPT_MOTION + TAIL, "a1"),
        ("A2", seed, PROMPT_MOTION + TAIL, "a2"),
        ("B1", seed, PROMPT_MOTION + TAIL, "b1"),
        ("B2", seed, PROMPT_STYLE_ONLY + TAIL, "b2"),
    ]
    return [(n, img, p, neg, s, length, tag) for n, s, p, tag in raw]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="", help="工程配置 json（含 jobs）")
    ap.add_argument("--shot", type=int, default=-1, help="探针镜号")
    ap.add_argument("--commit", action="store_true", help="真正提交渲染（默认干跑）")
    a = ap.parse_args()

    cfg_path = a.config or os.path.join(HOME, "project.json")
    if not cfg_path or not os.path.isfile(cfg_path):
        raise SystemExit("未找到工程配置，请设置 SHORTDRAMA_HOME 或传 --config")
    shot_no = a.shot if a.shot > 0 else int(os.environ.get("PROBE_SHOT", 1))
    cfg = load_project(cfg_path)
    shot = find_shot(cfg, shot_no)
    seed = 2000 + shot_no
    jobs = plan(shot_no, shot, seed)

    print("探针镜头 s{:02d}  {}x{}  {}步  fps={}".format(shot_no, W, H, STEPS, FPS))
    print("A组=同参复现性  B组=提示词敏感性  共{}次生成".format(len(jobs)))
    for name, img, prompt, neg, s, length, tag in jobs:
        kind = "动作链" if "torso twisting" in prompt else "仅风格"
        print("  {} seed={} frames={} prompt={}".format(name, s, length, kind))

    if not a.commit:
        print("\n[DRY-RUN] 未连接 ComfyUI，未写任何素材。确认后加 --commit。")
        return 0

    if not KIT or not os.path.isdir(KIT):
        raise SystemExit("真跑需设置 SHORTDRAMA_KIT 指向 shortdrama-kit")
    sys.path.insert(0, KIT)
    from sdlib import core
    p = core.load_project(cfg_path)
    c = core.Comfy(p["comfy"])
    if not c.online():
        print("ComfyUI 离线，拒绝提交。")
        return 2

    out_dir = os.path.join(HOME, "_probe")
    os.makedirs(out_dir, exist_ok=True)
    results = {}
    for name, img, prompt, neg, s, length, tag in jobs:
        wf = core.wf_i2v(p["comfy"], img, prompt, neg, s, length, W, H,
                         "probe/" + tag, fps=FPS)
        pid = c.submit(wf, "probe_" + tag)
        st, peak, dur, outs = c.wait(pid, budget=1500)
        if st != "ok" or not outs:
            print("  {} 失败: {}".format(name, st))
            continue
        import shutil
        dst = os.path.join(out_dir, "{}.mp4".format(name))
        shutil.copy2(c.fetch(outs[0]), dst)
        results[name] = {"path": dst, "hash": frame_hash(dst),
                         "motion": motion_score(dst)}
        print("  {} ok  hash={}  motion={:.4f}".format(
            name, results[name]["hash"][:12], results[name]["motion"]))

    verdict = {}
    if "A1" in results and "A2" in results:
        verdict["A_确定性"] = ("可复现" if results["A1"]["hash"] == results["A2"]["hash"]
                              else "不可复现(需先修确定性)")
    if "B1" in results and "B2" in results:
        diff = abs(results["B1"]["motion"] - results["B2"]["motion"])
        verdict["B_敏感性"] = {
            "motion_B1": round(results["B1"]["motion"], 5),
            "motion_B2": round(results["B2"]["motion"], 5),
            "diff": round(diff, 5),
            "判定": ("输入敏感(改提示词有效)" if diff > 0.003
                    else "输入不敏感(止损)"),
        }
    report = {"probe_shot": shot_no, "results": results, "verdict": verdict}
    rp = os.path.join(out_dir, "判定报告.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("\n判定:", json.dumps(verdict, ensure_ascii=False))
    print("报告:", rp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
