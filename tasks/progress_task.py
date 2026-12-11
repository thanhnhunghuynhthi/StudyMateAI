from collections.abc import Callable

from crewai import Task
from pydantic import Field


class ProgressTask(Task):
    """Báo tiến trình trên luồng đồng bộ gọi Crew.kickoff."""

    on_start: Callable[[], None] = Field(exclude=True, repr=False)

    def execute_sync(self, agent=None, context=None, tools=None):
        self.on_start()
        return super().execute_sync(agent=agent, context=context, tools=tools)

