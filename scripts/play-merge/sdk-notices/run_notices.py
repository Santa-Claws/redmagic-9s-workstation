"""Rebuild the disabled startup profile with app-local notification dismissals."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "sdk-policy"), str(here)]
import test as policy_runner
import notices

if __name__ == "__main__":
    policy_runner.main(notices)
