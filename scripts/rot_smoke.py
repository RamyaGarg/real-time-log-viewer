import asyncio, json, httpx, pathlib

BASE = "http://localhost:8001"
LOG = pathlib.Path("logs/app.log")

async def main():
    events = []
    done = asyncio.Event()
    async with httpx.AsyncClient() as c:
        async def drain(stream):
            async for line in stream.aiter_lines():
                if line.startswith("data: "):
                    e = json.loads(line[6:])
                    events.append(e)
                    if e.get("type") == "line" and "after rotation" in e.get("text", ""):
                        done.set()
                        return
        async with c.stream("GET", BASE + "/events?lines=0", timeout=30) as s:
            dr = asyncio.create_task(drain(s))
            await asyncio.sleep(0.5)
            # simulate rotation: truncate the log file, then append new content
            LOG.write_text("")
            await asyncio.sleep(0.8)
            await c.post(BASE + "/log/append", json={"count": 2, "message": "after rotation"})
            await asyncio.wait_for(done.wait(), timeout=10)
            dr.cancel()
        types = [e["type"] for e in events]
        print("events:", types[:6])
        assert "status" in types, "rotation status event missing"
        si = types.index("status")
        assert any("after rotation" in e.get("text","") for e in events[si+1:]), "lines after rotation missing"
        print("OK: rotation detected, status before new lines, new lines streamed")

asyncio.run(main())
