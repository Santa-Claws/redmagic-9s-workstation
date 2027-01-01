"""Rebuild the disabled companion's own code without a platform classpath."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "sdk-policy"), str(here.parent / "sdk-notices"), str(here.parent / "sdk-package"),
               str(here.parent / "sdk-runtime"), str(here)]
import test as policy_runner
import apply_sdk

if __name__ == "__main__":
    policy_runner.main(apply_sdk)
