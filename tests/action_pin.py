"""Run from the repository root with the history of action.yml available."""
from pathlib import Path
import re
import subprocess

program = "git-verify-range"
readme = Path("README.md").read_text().split("## In GitHub Actions\n", 1)[1].split("\n## ", 1)[0]
action = Path("action.yml").read_bytes()
revision = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", "action.yml"], text=True).strip()
if subprocess.check_output(["git", "show", revision + ":action.yml"]) != action:
    raise SystemExit("Commit action.yml before updating the example.")
uses = set(re.findall(r"^ *- +uses: +BackendCat/(\S+)", readme, re.M))
if uses != {f"{program}@{revision}"}:
    raise SystemExit(f"Use BackendCat/{program}@{revision} in the README.")

versions = set(re.findall(rf"\b{re.escape(program)} (\d+\.\d+\.\d+)(?=[.,]?\s|$)", readme))
if len(versions) != 1:
    raise SystemExit("Name the program version in the GitHub Actions section.")
version = versions.pop()
script = action.decode()
if re.findall(r"^ +archive=(\S+)", script, re.M) != [f"{program}-{version}-linux-x86_64.tar.gz"]:
    raise SystemExit("The README and the archive version disagree.")
url = f"https://github.com/BackendCat/{program}/releases/download/v{version}/$archive"
if re.findall(r'"(https://[^"]+)"', script).count(url) != 1:
    raise SystemExit("Check the download repository and release tag.")
