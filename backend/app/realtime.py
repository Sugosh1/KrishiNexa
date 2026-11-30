"""WebSocket rooms: one room per listing. Every viewer of a listing receives new bids instantly."""
import asyncio
from collections import defaultdict

from fastapi import WebSocket


class ListingRooms:
    def __init__(self):
        self.rooms: dict[int, set[WebSocket]] = defaultdict(set)
        self.loop: asyncio.AbstractEventLoop | None = None

    async def join(self, listing_id: int, ws: WebSocket):
        await ws.accept()
        self.rooms[listing_id].add(ws)

    def leave(self, listing_id: int, ws: WebSocket):
        self.rooms[listing_id].discard(ws)
        if not self.rooms[listing_id]:
            self.rooms.pop(listing_id, None)

    async def broadcast(self, listing_id: int, message: dict):
        dead = []
        for ws in list(self.rooms.get(listing_id, ())):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.leave(listing_id, ws)

    def broadcast_threadsafe(self, listing_id: int, message: dict):
        """For code running outside the event loop (sync endpoints run in a worker thread)."""
        if self.loop and listing_id in self.rooms:
            asyncio.run_coroutine_threadsafe(self.broadcast(listing_id, message), self.loop)


rooms = ListingRooms()
