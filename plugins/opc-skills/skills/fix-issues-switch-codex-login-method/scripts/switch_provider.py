"""Switch provider metadata in local Codex rollouts and their SQLite index."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
from contextlib import ExitStack
from urllib.parse import urlsplit
from uuid import UUID

NODE = """
const z = require('node:zlib'), fs = require('node:fs');
const {pipeline} = require('node:stream/promises');
const [mode, src, dst] = process.argv.slice(1);
pipeline(fs.createReadStream(src), mode === 'decode' ?
  z.createZstdDecompress() : z.createZstdCompress(), fs.createWriteStream(dst))
  .catch(() => process.exitCode = 1);
"""


def codec(mode, source, dest):
    for node in (shutil.which("node"), "/Applications/ChatGPT.app/Contents/Resources/node",
                 "/Applications/Codex.app/Contents/Resources/node"):
        if node and Path(node).is_file() and subprocess.run(
            [node, "-e", "process.exit(typeof require('zlib').createZstdDecompress==='function'?0:1)"]
        ).returncode == 0:
            subprocess.run([node, "-e", NODE, mode, source, dest], check=True)
            return
    raise ValueError("需要支持 Zstandard 的 Node")


def inspect(db, row, home, target, apply):
    tid, location, indexed = row
    UUID(tid)
    path = Path(location)
    if not path.is_file() and Path(location + ".zst").is_file():
        path = Path(location + ".zst")
    if not path.resolve().is_relative_to((home / "sessions").resolve()):
        raise ValueError("历史路径不在 sessions 中")
    with ExitStack() as stack:
        if apply:
            folder = home / "thread-writer-locks"
            folder.mkdir(exist_ok=True)
            lock = stack.enter_context((folder / (tid + ".lock")).open("a+b"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        temp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        compressed = path.suffix == ".zst"
        raw = path
        if compressed:
            raw = temp / "raw"
            codec("decode", path, raw)
        with raw.open("rb") as stream:
            line = stream.readline()
        record = json.loads(line)
        payload = record["payload"]
        if record["type"] != "session_meta" or payload["id"] != tid:
            raise ValueError("历史首行类型或会话 ID 不符")
        old = payload["model_provider"]
        if old == indexed == target:
            return "已对齐"
        if old != target:
            matches = list(re.finditer(rb'"model_provider"\s*:\s*("(?:\\.|[^"\\])*")', line))
            if len(matches) != 1 or json.loads(matches[0][1]) != old:
                raise ValueError("无法唯一定位历史字段")
            new = json.dumps(target, ensure_ascii=False).encode()
            a, b = matches[0].span(1)
            if b-a != len(new):
                raise ValueError("服务商标识长度不同，无法保留历史偏移")
            replacement = line[:a] + new + line[b:]
        if apply:
            if old != target:
                if compressed:
                    with raw.open("r+b") as out:
                        out.write(replacement)
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
                    stage = Path(out.name)
                    stack.callback(stage.unlink, missing_ok=True)
                    if not compressed:
                        with raw.open("rb") as src:
                            src.seek(len(line))
                            out.write(replacement)
                            shutil.copyfileobj(src, out)
                if compressed:
                    codec("encode", raw, stage)
                shutil.copymode(path, stage)
                os.replace(stage, path)
            db.execute("update threads set model_provider=? where id=?", (target, tid))
            db.commit()
        return f"{'已切换' if apply else '待切换'} 索引={indexed} 历史={old}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", type=UUID)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    home = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").resolve()
    config = tomllib.loads((home/"config.toml").read_text())
    target = config["model_provider"]
    endpoint = config.get("model_providers", {}).get(target, {}).get("base_url")
    host = urlsplit(endpoint).hostname if endpoint else None
    print(f"目标={target} 主机={host or '未显式配置'} 范围={args.id or '全部未归档用户会话'}")
    if args.apply and not host:
        raise ValueError("配置缺少可核对的目标主机")
    db = sqlite3.connect((home/"state_5.sqlite").as_uri() + ("?mode=rw" if args.apply else "?mode=ro"), uri=True)
    query = """select id,rollout_path,model_provider from threads where archived=0
               and source in ('cli','vscode','exec','appServer') and agent_role is null
               and (agent_path is null or agent_path='/root')"""
    if args.id:
        query += " and id=?"
    params = (str(args.id),) if args.id else ()
    ids = [r[0] for r in db.execute(query, params)]
    aligned = errors = 0
    for tid in ids:
        try:
            if args.apply:
                db.execute("begin immediate")
            row = db.execute(query + " and id=?", (*params, tid)).fetchone()
            if not row:
                raise ValueError("会话范围已变化")
            result = inspect(db, row, home, target, args.apply)
            aligned += result == "已对齐" or args.apply
            print(tid, result)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError) as exc:
            errors += 1
            print(tid, "异常", str(exc))
        finally:
            db.rollback()
    print(f"选中={len(ids)} 两处对齐={aligned} 异常={errors}")
    return int(bool(errors or (args.id and not ids)))


if __name__ == "__main__":
    sys.exit(main())
