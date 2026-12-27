"""Subprocess entry point: real CLI with the deterministic fake runner injected."""

import os
import sys

from fakes import ScriptedRunner

from crewai_sdlc_poc.cli import main


def run() -> int:
    log_path = os.environ["E2E_CALL_LOG"]
    return main(
        argv=sys.argv[1:],
        runner_factory=lambda: ScriptedRunner(log_path),
        write_evidence=True,
    )


if __name__ == "__main__":
    raise SystemExit(run())
