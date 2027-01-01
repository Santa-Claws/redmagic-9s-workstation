"""Run a protocol-only subset of the disabled SDK companion."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "sdk-app"), str(here)]
from run_sdk import policy_runner
import protocol

if __name__ == "__main__":
    policy_runner.main(protocol)
