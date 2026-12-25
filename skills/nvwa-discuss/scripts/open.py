#!/usr/bin/env python3
"""开一个真实的子会话，并把 seed 作为它的第一条消息。

用法：
  open.py --title "鉴权方案 / q1" [--dir /abs/path] < seed.md

输出（stdout）：{"session": "ses_...", "title": "..."}

环境：需要能连上正在运行的服务。PATH 上的 `opencode` 可能是旧的 1.x
（没有 api 子命令），所以优先用 opencode-cli，再退回 App 内置路径。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys


def find_cli() -> str:
    cands = [
        shutil.which("opencode-cli"),
        "/Applications/OpenCode.app/Contents/Resources/opencode-cli",
        os.path.expanduser("~/.local/bin/opencode-cli"),
    ]
    for c in cands:
        if c and os.access(c, os.X_OK):
            return c
    sys.exit("找不到 opencode-cli；请先确认 OpenCode 已安装并运行")


def api(cli: str, method: str, path: str, body=None):
    cmd = [cli, "api", method, path]
    if body is not None:
        cmd += ["--data", json.dumps(body, ensure_ascii=False)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"API 调用失败: {method} {path}\n{r.stderr.strip() or r.stdout.strip()}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        sys.exit(f"API 返回不是 JSON: {r.stdout[:400]}")


def unwrap(d):
    """路由返回 {"data": ...}；兼容裸对象。"""
    return d.get("data", d) if isinstance(d, dict) else d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--dir", default=None)
    ap.add_argument("--seed-file", default=None, help="brief 文件；省略则从 stdin 读")
    args = ap.parse_args()

    cli = find_cli()

    # 继承父会话的 model / agent：不继承就会落到全局默认模型，
    # 而默认模型可能指向证书链不完整的 provider（UNABLE_TO_VERIFY_LEAF_SIGNATURE）。
    model = agent = None
    directory = args.dir
    sid = os.environ.get("OPENCODE_SESSION_ID")
    if sid:
        try:
            cur = unwrap(api(cli, "get", f"/api/session/{sid}"))
        except SystemExit:
            cur = {}
        directory = directory or (cur.get("location") or {}).get("directory")
        m = cur.get("model")
        if isinstance(m, dict):
            model = {k: m[k] for k in ("id", "providerID", "variant") if k in m}
        agent = cur.get("agent")
    directory = directory or os.getcwd()

    if args.seed_file:
        with open(os.path.expanduser(args.seed_file), encoding="utf-8") as f:
            seed = f.read()
    else:
        seed = sys.stdin.read()
    if not seed.strip():
        sys.exit("seed 为空；请用 --seed-file 或 stdin 传入")

    body = {"title": args.title, "location": {"directory": directory}}
    if model:
        body["model"] = model
    if agent:
        body["agent"] = agent

    created = unwrap(api(cli, "post", "/api/session", body))
    new_id = created.get("id")
    if not new_id:
        sys.exit(f"建会话失败，返回：{created}")

    api(cli, "post", f"/api/session/{new_id}/prompt", {"text": seed})

    print(json.dumps({"session": new_id, "title": args.title}, ensure_ascii=False))


if __name__ == "__main__":
    main()
