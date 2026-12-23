"""Host-side Harbor adapter for variable-star-vetting only."""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from harbor.agents.base import BaseAgent


class StarSwarm(BaseAgent):
    @staticmethod
    def name():
        return "slough-stars"

    def version(self):
        return "0.1.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if "target_" not in instruction or "/root/results/output.csv" not in instruction:
            raise ValueError("Expected the variable-star-vetting task")
        with TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            await environment.download_dir("/root/data", data)
            if (data / "data").is_dir():
                data = data / "data"
            out = Path(tmp) / "run"
            cmd = ["uv", "run", str(Path(__file__).with_name("swarm.py").resolve()),
                   "--data", str(data), "--out", str(out),
                   "--port", os.getenv("STARS_PG_PORT", "5433"),
                   "--http", os.getenv("STARS_HTTP_PORT", "8080")]
            if os.getenv("STARS_AGENT"):
                cmd.extend(["--agent", os.environ["STARS_AGENT"]])
            self.logs_dir.mkdir(exist_ok=True, parents=True)
            with (self.logs_dir / "swarm.log").open("w") as log:
                proc = await asyncio.create_subprocess_exec(
                    *cmd, stdout=log, stderr=asyncio.subprocess.STDOUT)
                try:
                    if await proc.wait():
                        raise RuntimeError("Star swarm failed. See swarm.log")
                except asyncio.CancelledError:
                    if proc.returncode is None:
                        proc.kill()
                        await proc.wait()
                    raise
            (self.logs_dir / "comparison.csv").write_bytes((out / "comparison.csv").read_bytes())
            await environment.upload_file(out / "output.csv", "/root/results/output.csv")
