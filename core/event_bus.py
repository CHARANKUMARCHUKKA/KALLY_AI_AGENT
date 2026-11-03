"""
Asynchronous Event Bus for Kally.
Decouples agent communications, telemetry feeds, and interface updates.
"""

import asyncio
from typing import Callable, Dict, List, Any
from collections import defaultdict


class EventBus:
    def __init__(self):
        self._subscribers: Dict[str, List[Callable[[Dict[str, Any]], Any]]] = defaultdict(list)

    def subscribe(self, event_type: str, callback: Callable[[Dict[str, Any]], Any]):
        self._subscribers[event_type].append(callback)

    def unsubscribe(self, event_type: str, callback: Callable[[Dict[str, Any]], Any]):
        if callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)

    def publish(self, event_type: str, data: Dict[str, Any]):
        """Publishes event to all registered subscribers."""
        for callback in self._subscribers.get(event_type, []):
            try:
                if asyncio.iscoroutinefunction(callback):
                    asyncio.create_task(callback(data))
                else:
                    callback(data)
            except Exception as e:
                print(f"[EventBus Error] Event '{event_type}' subscriber error: {e}")


# Global event bus singleton
bus = EventBus()
