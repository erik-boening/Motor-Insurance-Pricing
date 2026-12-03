"""Read-only checks of reachable history and synthetic binary metadata.

A clean result is not a legal, privacy or security guarantee. No matched
credentials or email addresses are emitted.
"""
import io
import re
import subprocess
from zipfile import ZipFile

from openpyxl import load_workbook
from PIL import Image
from .portfolio_snapshot import FILES, MANIFEST

EXACT = {
    "README.md", "LICENSE", ".gitignore", ".gitattributes", "requirements.txt",
    "pytest.ini", ".github/workflows/tests.yml",
    ".github/workflows/build-snapshot.yml", "docs/METHODIK.md",
    "selected/SYNTHETIC_calculator_preview.png",
    "docs/REPRODUKTION.md", "docs/figures/README.md",
    "docs/STUDIENARCHIV.md", "docs/TECHNISCHER_ANHANG.md",
    "docs/figures/visualisierungen.py", "docs/figures/age_study_runs.csv",
    "docs/figures/01_schadenhaeufigkeit.svg",
    "docs/figures/02_schadenbedarf.svg",
    "docs/figures/03_modellkomplexitaet.svg",
}
SECRET_PATTERNS = (
    rb"gh[pousr]_[A-Za-z0-9]{30,}",
    rb"github_pat_[A-Za-z0-9_]{50,}",
    rb"(?:AKIA|ASIA)[A-Z0-9]{16}",
    rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----",
)

def git(*args):
    return subprocess.check_output(["git", *args])

def allowed(path):
    # Accept both the original and the relocated reference paths in history.
    for new, old in (("archive/fixed/", "current/"), ("archive/legacy/", "demo/"), ("tariff/", "selected/")):
        if path.startswith(new):
            path = old + path[len(new):]
            break
    return (path in EXACT
            or bool(re.fullmatch(r"(?:src|tests)/[a-zA-Z0-9_]+\.py", path))
            or path in {"demo/" + name for name in (*FILES, MANIFEST)}
            or path in {folder + "/" + name for folder in ("current", "selected") for name in (
                "SYNTHETIC_calculator.xlsx", "SYNTHETIC_coefficients.csv",
                "SYNTHETIC_lift.csv", "SYNTHETIC_lift.svg",
                "SYNTHETIC_metrics.json", "SYNTHETIC_oracle_profiles.csv",
                "SYNTHETIC_tariff.csv")})

def check_binary(path, data):
    if path.endswith(".xlsx"):
        with ZipFile(io.BytesIO(data)) as archive:
            if any(name.startswith(("xl/externalLinks/", "xl/embeddings/"))
                   or name.endswith("vbaProject.bin") for name in archive.namelist()):
                raise ValueError("Unexpected embedded or external workbook content")
        book = load_workbook(io.BytesIO(data), read_only=True)
        try:
            allowed_sheets = [{"Calculator", "Factors"}, {"Calculator", "Factors", "Choices"}]
            if path in ("selected/SYNTHETIC_calculator.xlsx", "tariff/SYNTHETIC_calculator.xlsx"):
                allowed_sheets.append({"Tarifrechner", "Tarifvergleich", "Tariffaktoren", "Erlaeuterungen", "Rechenweg"})
            if set(book.sheetnames) not in allowed_sheets:
                raise ValueError("Unexpected workbook sheets")
            props = book.properties
            if props.creator not in (None, "", "openpyxl") or props.lastModifiedBy not in (None, "", "openpyxl"):
                raise ValueError("Workbook author metadata requires review")
        finally:
            book.close()
    elif path.endswith(".png"):
        with Image.open(io.BytesIO(data)) as img:
            if img.format != "PNG":
                raise ValueError("Unexpected image format")
            if set(img.info) - {"Software", "dpi", "gamma", "srgb", "transparency"}:
                raise ValueError("Unexpected image metadata requires review")
            img.verify()

def main():
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("Full history required")
    commits = git("rev-list", "--all", "HEAD").decode().splitlines()
    emails = git("log", "--all", "HEAD", "--format=%ae%n%ce").decode().splitlines()
    if any(e and not (e.endswith("@users.noreply.github.com") or e == "noreply@github.com")
           for e in emails):
        raise ValueError("Non-noreply commit metadata requires review")
    seen = set()
    binary_count = 0
    for commit in commits:
        for entry in git("ls-tree", "-r", "-z", commit).split(b"\0"):
            if not entry:
                continue
            meta, raw_path = entry.split(b"\t", 1)
            mode, kind, sha = meta.decode().split()
            path = raw_path.decode("utf-8")
            if mode != "100644" or kind != "blob" or not allowed(path):
                raise ValueError("Unexpected historical path or Git object")
            if (path, sha) in seen:
                continue
            seen.add((path, sha))
            data = git("cat-file", "blob", sha)
            if path.endswith((".xlsx", ".png")):
                check_binary(path, data)
                binary_count += 1
            else:
                data.decode("utf-8")
                if any(re.search(pattern, data) for pattern in SECRET_PATTERNS):
                    raise ValueError("Potential credential pattern requires private review")
                if path.endswith(".csv") and not data.splitlines():
                    raise ValueError("Empty CSV requires review")
                if path.endswith(".csv") and re.search(
                    rb"(?i)(?:^|,)(?:idpol|policy_id|claim_id)(?:,|$)",
                    data.splitlines()[0]):
                    raise ValueError("Unexpected individual identifier column")
    print(f"Reachable history checked: {len(commits)} commits, "
          f"{len(seen)} path/blob pairs, {binary_count} binary versions.")
    print("No automated flags; manual release approval still required.")

if __name__ == "__main__":
    main()
