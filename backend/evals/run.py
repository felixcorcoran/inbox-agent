"""Command line for the evals. See backend/evals/__init__.py."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from evals.harness import report, run
from inbox_api.agent.openai_compat import OpenAICompatible
from inbox_api.settings import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent evals on the demo business")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true", help="ask the real model and record")
    mode.add_argument("--live", action="store_true", help="ask the real model, record nothing")
    parser.add_argument("--only", help="run one scenario by name")
    parser.add_argument("--report", type=Path, help="also write the report to this file")
    args = parser.parse_args()

    settings = get_settings()
    chosen = "record" if args.record else "live" if args.live else "replay"
    live = None
    if chosen != "replay":
        if not settings.llm_api_key:
            print("LLM_API_KEY (or GEMINI_API_KEY) is needed for --record and --live")
            return 2
        live = OpenAICompatible(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            models=settings.llm_models,
            embedding_model=settings.embedding_model,
        )

    owner = create_engine(settings.database_url, poolclass=NullPool)
    outcomes = run(owner, mode=chosen, live=live, only=args.only)
    text = report(outcomes, chosen)
    print(text)
    if args.report:
        args.report.write_text(text)
    return 0 if all(o.passed for o in outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
