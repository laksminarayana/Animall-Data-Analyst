import subprocess
import sys
from pathlib import Path


BASE = Path(__file__).resolve().parent


def run(script: str) -> None:
    subprocess.run([sys.executable, str(BASE / "scripts" / script)], cwd=BASE, check=True)


if __name__ == "__main__":
    run("clean_data.py")
    run("inspect_data.py")
    run("run_analysis.py")
    run("generate_reports.py")
    print("Project generation complete.")
    print("Launch dashboard with: python -m streamlit run dashboard/app.py")
