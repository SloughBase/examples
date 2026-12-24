"""POSIX cancellation regression test without Harbor or a database."""
import asyncio
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from runner_lifecycle import run_group, terminate


def launch(root):
    signal.signal(signal.SIGTERM, terminate)
    try:
        with subprocess.Popen([sys.executable, __file__, "worker", root]) as worker:
            worker.wait()
    finally:
        (root / "cleanup").touch()


def work(root):
    signal.signal(signal.SIGTERM, terminate)
    try:
        (root / "ready").touch()
        time.sleep(10)
    finally:
        (root / "worker_stopped").touch()


class Cancellation(unittest.IsolatedAsyncioTestCase):
    async def test_group_termination_allows_cleanup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (root / "log").open("w") as log:
                cmd = [sys.executable, __file__, "runner", tmp]
                task = asyncio.create_task(run_group(cmd, log))
                for _ in range(200):
                    if (root / "ready").exists():
                        break
                    await asyncio.sleep(.02)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertTrue((root / "worker_stopped").exists())
            self.assertTrue((root / "cleanup").exists())


if __name__ == "__main__":
    if sys.argv[1:2] == ["runner"]:
        launch(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["worker"]:
        work(Path(sys.argv[2]))
    else:
        unittest.main()
