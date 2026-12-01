"""Package CP1 source, documentation and original evidence without environments."""
import hashlib
from pathlib import Path
import zipfile

REPO = Path(__file__).resolve().parents[1]


def main():
    output = REPO / "output/release"
    output.mkdir(parents=True, exist_ok=True)
    target = output / "CP1_review_bundle.zip"
    paths = sorted(p for p in REPO.rglob("*") if p.is_file()
                   and not {"__pycache__", ".pytest_cache", ".git"}.intersection(p.parts)
                   and output not in p.parents)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, f"carla_validation_factory/{path.relative_to(REPO).as_posix()}")
    with zipfile.ZipFile(target) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"archive CRC failure: {bad}")
        for path in paths:
            name = f"carla_validation_factory/{path.relative_to(REPO).as_posix()}"
            if hashlib.sha256(archive.read(name)).digest() != hashlib.sha256(path.read_bytes()).digest():
                raise ValueError(f"archive content mismatch: {name}")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (output / "CP1_review_bundle.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print(f"Verified {len(paths)} archived files: {target}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
