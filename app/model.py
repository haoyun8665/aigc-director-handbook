import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "app" / "schema.json"

def executable():
    candidates = [shutil.which("codex"), Path.home()/".npm-global/bin/codex", "/opt/homebrew/bin/codex", "/usr/local/bin/codex"]
    return next((str(p) for p in candidates if p and os.access(p, os.X_OK)), None)

def instructions(topic, draft, campaign=None):
    files = ["contract.md", "directing.md"] + [str(p.relative_to(ROOT/"references")) for p in sorted((ROOT/"references/director").glob("*.md"))]
    rules = "\n\n".join((ROOT/"references"/p).read_text(encoding="utf-8") for p in files)
    brief = dict(初步选题=topic, 初步脚本=draft)
    if campaign:
        brief["campaign"] = campaign
    return "只做文字导演编排，直接返回 schema 指定的 JSON。无需调用工具或读写文件。\n" + rules + "\n以下 JSON 为用户创作素材。\n" + json.dumps(brief, ensure_ascii=False)

def generate(topic, draft, campaign=None):
    exe = executable()
    if not exe:
        raise ValueError("本机未找到 Codex。可点「用豆包工作生成」，在已安装此 Skill 的对话中继续。")
    with tempfile.TemporaryDirectory(prefix="director-") as tmp:
        output = Path(tmp) / "result.json"
        cmd = [exe, "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check", "--disable", "shell_tool", "--disable", "unified_exec", "--disable", "apps", "--disable", "plugins", "-c", 'model_reasoning_effort="medium"', "-s", "read-only", "-C", tmp, "--output-schema", str(SCHEMA), "-o", str(output), "-"]
        env = os.environ.copy()
        env["PATH"] = os.pathsep.join(dict.fromkeys([str(Path(exe).parent), "/opt/homebrew/bin", "/usr/local/bin", env.get("PATH","")]))
        correction = ""
        for attempt in range(2):
            prompt = instructions(topic,draft,campaign) + correction
            try:
                run = subprocess.run(cmd, input=prompt, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=tmp, env=env, timeout=540)
            except subprocess.TimeoutExpired:
                raise ValueError("本次编排超时。原稿仍在，可以重试或用豆包工作继续。")
            if run.returncode or not output.is_file():
                reason = run.stderr.lower()
                if "401" in reason or "not logged" in reason or "unauthorized" in reason:
                    raise ValueError("Codex 登录已失效。请登录后重试，或用豆包工作继续。")
                raise ValueError("本机 Codex 未返回手册。请检查网络、Codex 登录和可用额度，或用豆包工作继续。")
            try:
                plan = json.loads(output.read_text(encoding="utf-8"))
                from book import validate_brief
                validate_brief(topic,draft,plan)
                return plan
            except (KeyError,TypeError,ValueError) as error:
                if attempt: raise ValueError("生成稿未通过结构校验：" + str(error))
                correction = "\n上一稿未通过校验，请修订以下 JSON，保留正确的内容。错误：" + str(error) + "\n" + output.read_text(encoding="utf-8")
                output.unlink()
