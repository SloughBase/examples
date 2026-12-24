"""POSIX process ownership for Harbor's host-side runners."""
import asyncio
import os
import signal
from concurrent.futures import ThreadPoolExecutor


async def run_group(cmd, log, grace=5):
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=log, stderr=asyncio.subprocess.STDOUT, start_new_session=True)
    try:
        if await proc.wait():
            raise RuntimeError(f"Runner failed. See {log.name}")
    except asyncio.CancelledError:
        # The leader can exit while a launcher or its children are still alive.
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            if sig == signal.SIGTERM:
                try:
                    await asyncio.wait_for(proc.wait(), timeout=grace)
                except asyncio.TimeoutError:
                    pass
        await proc.wait()
        raise


def terminate(signum, frame):
    # Unwind the runner's finally block so it can discard the cohort.
    raise SystemExit(128 + signum)


def run_workers(count, worker, jobs):
    pool = ThreadPoolExecutor(count)
    try:
        return list(pool.map(worker, jobs))
    finally:
        # A launcher may ignore TERM. Let cleanup run before Harbor escalates.
        pool.shutdown(wait=False, cancel_futures=True)
