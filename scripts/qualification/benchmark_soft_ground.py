"""Run one fresh-process mode of the M8 soft-ground decision experiment."""

from argparse import ArgumentParser
from pathlib import Path
from platform import machine, node, platform, processor

from robot_cleaner.evaluation.evidence.soft_ground import SoftGroundMode
from robot_cleaner.simulation.genesis.environment.soft_ground import (
    GenesisSoftGroundEvaluator,
    SoftGroundExperimentParameters,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=tuple(SoftGroundMode), required=True)
    parser.add_argument("--seed", type=int, default=812)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--settle-steps", type=int, default=200)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    parameters = SoftGroundExperimentParameters(
        seed=arguments.seed,
        repetitions=arguments.repetitions,
        settle_steps=arguments.settle_steps,
    )
    evaluator = GenesisSoftGroundEvaluator(SoftGroundMode(arguments.mode), parameters)
    try:
        result = evaluator.run(runner_identity=_runner_identity())
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(
            result.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        print(arguments.output)
    finally:
        evaluator.close()
        release_genesis_runtime()


def _runner_identity() -> str:
    return " | ".join(
        part for part in (node(), machine(), processor(), platform()) if part
    )


if __name__ == "__main__":
    main()
