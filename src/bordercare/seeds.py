"""Seed governance (docs/experiment_protocol.md §Seeds).

Master seeds are passed to :class:`numpy.random.SeedSequence` together with the
replication index and stream keys, so streams of different master seeds do not
overlap in practice.
"""

from __future__ import annotations

from pathlib import Path

TEST_SEEDS = range(0, 1000)  # unit/integration tests
DEV_MASTER_SEED = 20261218  # development (Milestone 3)
EVAL_MASTER_SEED = 90000001  # frozen evaluation (Milestone 4) - protected
SENSITIVITY_MASTER_SEED = 31000001  # exploratory sensitivity analyses (after evaluation)
N_DEV_REPS = 30
N_EVAL_REPS = 300

PURPOSES = ("development", "evaluation", "reproduction", "sensitivity", "exploratory")


class SeedPolicyError(RuntimeError):
    pass


def check_seed(master_seed: int, purpose: str, out_dir: Path | None = None) -> None:
    """Refuse seed/purpose/output combinations that would break the protocol."""
    if purpose not in PURPOSES:
        raise SeedPolicyError(f"unknown purpose {purpose!r}")
    if purpose == "evaluation":
        if master_seed != EVAL_MASTER_SEED:
            raise SeedPolicyError("evaluation runs must use the evaluation master seed")
        return
    if purpose == "reproduction":  # re-running frozen runs into a scratch directory
        if out_dir is not None and "frozen" in Path(out_dir).resolve().parts:
            raise SeedPolicyError("reproduction runs cannot write into results/frozen")
        return
    if master_seed == EVAL_MASTER_SEED:
        raise SeedPolicyError(
            "the evaluation master seed is reserved for the frozen evaluation "
            "and cannot be used for development, sensitivity or exploratory runs"
        )
    if out_dir is not None and "frozen" in Path(out_dir).resolve().parts:
        raise SeedPolicyError("non-evaluation runs cannot write into results/frozen")
