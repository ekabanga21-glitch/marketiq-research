import asyncio, json
from marketiq.core.db import db
from marketiq.markets.collect import run_jobs
async def m():
    r = await run_jobs(db, ["history","macro"], force=True, trigger="manual")
    print(json.dumps(r, default=str))
asyncio.run(m())
