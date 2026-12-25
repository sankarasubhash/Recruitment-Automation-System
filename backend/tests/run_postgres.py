"""Run the demo suite against a disposable loopback PostgreSQL cluster on Windows."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile


def main():
    bin_dir = Path(os.environ.get("PG_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
    with tempfile.TemporaryDirectory(prefix="approval-pg-") as tmp:
        data = str(Path(tmp) / "data")
        password = secrets.token_hex(24)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        pw = Path(tmp) / "init.pw"
        pw.write_text(password, encoding="ascii")
        subprocess.run([bin_dir / "initdb.exe", "-D", data, "-U", "demo",
                        "--auth=scram-sha-256", f"--pwfile={pw}", "--no-locale", "-E", "UTF8"],
                       check=True, stdout=subprocess.DEVNULL)
        pw.unlink()
        ctl = [bin_dir / "pg_ctl.exe", "-D", data, "-w"]
        subprocess.run(ctl + ["-o", f"-h 127.0.0.1 -p {port}", "-l", str(Path(tmp)/"pg.log"),
                              "start"], check=True)
        try:
            env = dict(os.environ, MEMBER6_TEST_PORT=str(port), MEMBER6_TEST_PASSWORD=password)
            return subprocess.call([sys.executable, "-m", "pytest", "tests/integration/test_approvals.py",
                                    "tests/integration/test_delivery.py", "-q", "--tb=short"], env=env)
        finally:
            subprocess.run(ctl + ["-m", "fast", "stop"], check=True)


if __name__ == "__main__":
    sys.exit(main())
