import os
import secrets
from pathlib import Path

home = Path(os.environ["CALENDAR_HOME"])
home.mkdir(parents=True, exist_ok=True)
env = home / "lab.env"
if not env.exists():
    os.umask(0o077)
    with env.open("x") as file:
        for key in (
            "DB_PASSWORD",
            "REDIS_PASSWORD",
            "CH_PASSWORD",
            "S3_PASSWORD",
            "SALT",
            "ENCRYPTION_KEY",
            "NEXTAUTH_SECRET",
        ):
            print(f"{key}={secrets.token_hex(32)}", file=file)
        print(f"LAB_PUBLIC=pk-lf-{secrets.token_hex(16)}", file=file)
        print(f"LAB_SECRET=sk-lf-{secrets.token_hex(24)}", file=file)
        print(f"LAB_PASSWORD=Cal-{secrets.token_hex(12)}!", file=file)
