#!/usr/bin/env bash
# Split the quality part of a run over SLURM tasks. A starting point: adjust it to
# your cluster. Run `scripts/setup.sh` first, on the same kind of node, because
# codecs are compiled for the CPU they run on.
#
#   sbatch --array=1-8 scripts/shards.sbatch mirrorless-raw-2048 results/big
#
# When all tasks are done, finish on a node that is not shared, so that nothing
# disturbs the timings:
#
#   srun --exclusive ./bench run --skip-build --dataset mirrorless-raw-2048 --output results/big
#
# 32 GB is enough for 2048 px photos. For full-size ones, allow about 300 bytes per
# pixel for every CPU, or lower --jobs.
#
#SBATCH --job-name=image-evaluation
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --requeue
set -euo pipefail
# Continues where it stopped if the task is requeued.
srun ./bench run --skip-build --dataset "$1" --output "$2" \
    --jobs "$SLURM_CPUS_PER_TASK" --shard "$SLURM_ARRAY_TASK_ID/$SLURM_ARRAY_TASK_COUNT"
