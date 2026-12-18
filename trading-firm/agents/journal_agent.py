"""JournalAgent — garde une trace de chaque décision dans journal/AAAA-MM.jsonl."""

import json
from pathlib import Path

from core.base_agent import BaseAgent
from core.message_bus import Message, MessageBus

TOPICS = ["signal.new", "signal.observed", "signal.exit", "order.rejected", "trade.filled", "trade.failed",
          "trade.closed", "position.close_failed", "firm.kill_switch"]
DEFAULT_DIR = Path(__file__).resolve().parent.parent / "journal"


class JournalAgent(BaseAgent):
    def __init__(self, bus: MessageBus, directory: Path | str = DEFAULT_DIR) -> None:
        super().__init__(name="JournalAgent", bus=bus)
        self.directory = Path(directory)

    async def setup(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        for topic in TOPICS:
            self.bus.subscribe(topic, self._write)

    async def _write(self, msg: Message) -> None:
        line = {"quand": msg.timestamp.isoformat(), "quoi": msg.topic, **msg.payload}
        with (self.directory / f"{msg.timestamp:%Y-%m}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
