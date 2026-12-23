"""Optional host-side Harbor agent for the pinned smart-meter-audit task."""
import asyncio
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from harbor.agents.base import BaseAgent


class MeterSwarm(BaseAgent):
    @staticmethod
    def name():
        return "slough-meter"

    def version(self):
        return "0.1.0"

    async def setup(self, environment):
        pass

    async def run(self, instruction, environment, context):
        if "/app/output/flagged_rows.csv" not in instruction:
            raise ValueError("Expected smart-meter-audit")
        with TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            await environment.download_dir("/app/data", data)
            if (data / "data").is_dir():
                data = data / "data"
            out = Path(tmp) / "trial"
            cmd = [sys.executable, str(Path(__file__).resolve().with_name("run.py")),
                   "--data", str(data), "--out", str(out),
                   "--port", os.getenv("METER_PG_PORT", "5433"),
                   "--http", os.getenv("METER_HTTP_PORT", "8080")]
            if os.getenv("METER_AGENT"):
                cmd.extend(["--agent", os.environ["METER_AGENT"]])
            self.logs_dir.mkdir(parents=True, exist_ok=True)
            with (self.logs_dir / "meter.log").open("w") as log:
                proc = await asyncio.create_subprocess_exec(
                    *cmd, stdout=log, stderr=asyncio.subprocess.STDOUT)
                try:
                    if await proc.wait():
                        raise RuntimeError("See meter.log")
                except asyncio.CancelledError:
                    if proc.returncode is None:
                        proc.kill()
                        await proc.wait()
                    raise
            for name in ("summary.json", "comparison.json", "checkpoint.json"):
                (self.logs_dir / name).write_bytes((out / name).read_bytes())
            await environment.exec(command="mkdir -p /app/output")
            await environment.upload_file(out / "flagged_rows.csv", "/app/output/flagged_rows.csv")
