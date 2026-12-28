from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from forge.experiments import run_study
from forge.io import save

if __name__ == "__main__":
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "out/stress")
    report = run_study(folder)
    save(folder / "virtual.json", report)
    print(report["summary"])
