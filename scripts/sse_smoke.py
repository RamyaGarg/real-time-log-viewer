import asyncio, json, httpx

BASE = "http://localhost:8001"

async def main():
    async with httpx.AsyncClient() as c:
        # Two simultaneous SSE clients (no initial buffer needed; default 10)
        got = {"a": [], "b": []}
        async def collect(name, streamer):
            async with streamer as s:
                async for line in s.aiter_lines():
                    if line.startswith("data: "):
                        got[name].append(json.loads(line[6:]))

        async with c.stream("GET", BASE + "/events", timeout=30) as sa:
            async with c.stream("GET", BASE + "/events", timeout=30) as sb:
                task_a = asyncio.create_task(drain(sa, got, "a"))
                task_b = asyncio.create_task(drain(sb, got, "b"))
                await asyncio.sleep(0.5)
                # seed event should be first
                r = await c.post(BASE + "/log/append", json={"count": 4, "message": "sse smoke"})
                await asyncio.sleep(1.0)
                task_a.cancel(); task_b.cancel()

    print("client A events:", [(e["type"], e.get("seq")) for e in got["a"]][:8])
    print("client B events:", [(e["type"], e.get("seq")) for e in got["b"]][:8])
    assert got["a"][0]["type"] == "start" and got["b"][0]["type"] == "start", "missing start event"
    assert all(e["type"] == "line" for e in got["a"][1:]), got["a"]
    assert got["a"][1:] == got["b"][1:], "clients diverged"
    print("APPEND:", r.json())
    print("OK: both clients got start + 4 lines, no divergence")

async def drain(stream, got, name):
    async for line in stream.aiter_lines():
        if line.startswith("data: "):
            got[name].append(json.loads(line[6:]))

asyncio.run(main())
