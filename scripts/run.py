"""Run the analysis on an isolated, short-lived MySQL server. No Python packages."""
import argparse
import csv
import io
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import tempfile
import time
from contextlib import contextmanager

from prepare import ROOT, prepare
from build_report import render


def mysql_bin(given):
    if given:
        return Path(given).resolve()
    found = shutil.which("mysqld")
    if found:
        return Path(found).resolve().parent
    home = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "MySQL"
    candidates = sorted(home.glob("MySQL Server */bin/mysqld.exe"), reverse=True)
    if candidates:
        return candidates[0].parent
    raise SystemExit("MySQL Server not found. Pass --mysql-bin with the full bin directory.")


def call(args, *, sql=None, file=None, timeout=180):
    options = {"stdin": file} if file is not None else {"input": sql.encode("utf-8")}
    proc = sp.run(args, **options, capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode("utf-8", errors="replace")[-2000:])
    return proc.stdout.decode("utf-8")


@contextmanager
def isolated_mysql(folder):
    # Never target the user's running server. No TCP, no service installation.
    # On Windows use a random shared-memory name. On Unix the private directory
    # (mode 0700) contains a socket. The temporary data directory is disposable.
    with tempfile.TemporaryDirectory(prefix="uci296-") as tmp:
        work = Path(tmp)
        data = work / "data"
        daemon = [str(folder / "mysqld"), "--no-defaults",
                  f"--basedir={folder.parent}", f"--datadir={data}",
                  "--skip-networking", "--mysqlx=OFF", "--skip-log-bin",
                  "--secure-file-priv=NULL", "--innodb-buffer-pool-size=128M",
                  f"--pid-file={work / 'server.pid'}"]
        if os.name == "nt":
            name = "--shared-memory-base-name=UCI296" + secrets.token_hex(12)
            daemon.extend(["--console", "--shared-memory", name])
            transport = ["--protocol=MEMORY", name]
        else:
            socket = f"--socket={work / 'mysql.sock'}"
            daemon.append(socket)
            transport = ["--protocol=SOCKET", socket]
        client = [str(folder / "mysql"), "--no-defaults", "--no-login-paths",
                  "--user=root", "--skip-password", "--default-character-set=utf8mb4",
                  "--batch", "--raw", *transport]
        print("Initializing temporary MySQL with TCP disabled...", flush=True)
        call([*daemon, "--initialize-insecure"], sql="", timeout=120)
        with (work / "server.log").open("wb") as log:
            process = sp.Popen(daemon, stdout=log, stderr=sp.STDOUT, stdin=sp.DEVNULL)
            ready = False
            try:
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        version = call(client, sql="SELECT VERSION();", timeout=5)
                        ready = True
                        print("Connected to MySQL", version.splitlines()[-1], flush=True)
                        break
                    except (RuntimeError, sp.TimeoutExpired):
                        time.sleep(0.4)
                if not ready:
                    raise RuntimeError((work / "server.log").read_text(errors="replace")[-2000:])
                yield client
            finally:
                if process.poll() is None:
                    if ready:
                        try:
                            call(client, sql="SHUTDOWN;", timeout=15)
                            process.wait(timeout=30)
                        except (RuntimeError, sp.TimeoutExpired):
                            pass
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=15)


def export(client, out):
    for file in ("03_analysis.sql", "04_checks.sql"):
        script = (ROOT / "sql" / file).read_text(encoding="utf-8")
        segments = re.split(r"^-- result: ([a-z0-9_]+)\s*$", script, flags=re.M)
        for name, query in zip(segments[1::2], segments[2::2]):
            raw = call(client, sql=segments[0] + "\n" + query)
            table = list(csv.reader(io.StringIO(raw), delimiter="\t", quoting=csv.QUOTE_NONE))
            if len(table) < 2 or any(len(row) != len(table[0]) for row in table):
                raise RuntimeError(f"Incomplete query result in {name}")
            if name == "checks" and any(int(row[1]) != 0 for row in table[1:]):
                raise RuntimeError(f"SQL checks failed: {table[1:]}")
            with (out / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows(table)
            print(f"  {name}: {len(table) - 1} rows", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mysql-bin", help="Directory containing mysql and mysqld")
    args = parser.parse_args()
    folder = mysql_bin(args.mysql_bin)
    script = prepare()
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as staging:
        out = Path(staging)
        with isolated_mysql(folder) as client:
            with script.open("rb") as f:
                call(client, file=f, timeout=300)
            export(client, out)
        for result in out.glob("*.csv"):
            result.replace(results / result.name)
    print("Temporary instance closed. Results are in", results)
    render()


if __name__ == "__main__":
    main()
