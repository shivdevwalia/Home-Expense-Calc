"""Send a slow answer to the browser while a worker thread is still producing it."""

import asyncio
import json
import logging

import anyio
from fastapi import HTTPException
from starlette.responses import Response

SEND_SECONDS = 10


class LiveResponse(Response):
    """Newline-separated JSON events: any number of text, then one done or error.

    work(on_text) runs in a thread and returns the final result. Until its first text, errors are
    ordinary HTTP errors. It always runs to its end, even when the client hangs up, so an answer
    is saved and its database connection is idle before the request's dependencies close.
    """

    media_type = "application/x-ndjson"

    def __init__(self, work):
        # Proxies that compress would hold small pieces of text back.
        super().__init__(headers={"Cache-Control": "no-store, no-transform"})
        del self.headers["content-length"]
        self.work = work

    async def __call__(self, scope, receive, send):
        loop, queue = asyncio.get_running_loop(), asyncio.Queue()
        started = connected = False
        failure = None

        def put(event):
            loop.call_soon_threadsafe(queue.put_nowait, event)

        def run():
            try:
                result = self.work(lambda text: put({"type": "text", "text": text}))
                put({"type": "done", "result": result})
            except Exception as error:
                put(error)

        async def write(message):
            nonlocal connected
            if not connected:
                return
            connected = False
            with anyio.move_on_after(SEND_SECONDS):
                try:
                    await send(message)
                    connected = True
                except Exception:  # The client hung up. Its answer is still saved.
                    return

        with anyio.CancelScope(shield=True):
            async with anyio.create_task_group() as group:
                group.start_soon(anyio.to_thread.run_sync, run)
                final = False
                while not final:
                    event = await queue.get()
                    if isinstance(event, Exception):
                        if not started:
                            failure = event
                            break
                        event = self.failed(event)
                    if not started:
                        started = connected = True
                        await write(
                            {
                                "type": "http.response.start",
                                "status": self.status_code,
                                "headers": self.raw_headers,
                            }
                        )
                    final = event["type"] in {"done", "error"}
                    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
                    await write(
                        {"type": "http.response.body", "body": line.encode(), "more_body": True}
                    )
                if started:
                    await write({"type": "http.response.body", "body": b"", "more_body": False})
        if failure:
            raise failure

    @staticmethod
    def failed(error):
        if isinstance(error, HTTPException):
            return {"type": "error", "detail": error.detail}
        logging.getLogger("home_expense").error("stream_failed category=%s", type(error).__name__)
        return {"type": "error", "detail": "Request failed. Please try again."}
