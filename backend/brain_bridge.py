"""Private Unix socket service. Only recall(CHUNKS) is exposed to Counsel."""
import asyncio
import os
import httpx

from fastapi import FastAPI, HTTPException
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
DATASETS = {"barnet_network", "barnet_servers", "barnet_brain", "barnet_general"}


class Query(BaseModel):
    query: str = Field(min_length=3, max_length=240)
    dataset: str


async def recall(body):
    endpoint = os.getenv("BRAIN_LOCAL_MCP", "http://127.0.0.1:8080/mcp")
    if not endpoint.startswith("http://127.0.0.1:8080/"):
        raise ValueError("Expected local proxy")
    async with (
        httpx.AsyncClient(trust_env=False, timeout=httpx.Timeout(10, read=55)) as client,
        streamable_http_client(endpoint, http_client=client) as (read, write, _),
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            reply = await session.call_tool("recall", {
                "query": body.query, "datasets": body.dataset,
                "search_type": "CHUNKS", "top_k": 3,
            })
            if reply.isError:
                raise RuntimeError("Recall failed")
            return "\n".join(c.text for c in reply.content if c.type == "text")[:6000]


@app.post("/preview")
async def preview(body: Query):
    if body.dataset not in DATASETS:
        raise HTTPException(400)
    try:
        return {"text": await asyncio.wait_for(recall(body), timeout=55)}
    except Exception:
        raise HTTPException(503, "MCP recall unavailable") from None
