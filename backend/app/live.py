"""Opt-in host for a traced run against the configured provider accounts."""
import os
from decimal import Decimal, InvalidOperation

import httpx
from dotenv import dotenv_values
from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from langsmith import Client, tracing_context

from research_engine.providers import WebProviders
from research_engine.usage import Rates

from .database import LOCAL_ENV
from .research import run_research


def live_settings():
    env = {**dotenv_values(LOCAL_ENV), **os.environ}
    required = ("LANGSMITH_API_KEY", "LANGSMITH_PROJECT", "GEMINI_API_KEY", "GEMINI_MODEL", "TAVILY_API_KEY",
                "GEMINI_INPUT_USD_PER_MILLION", "GEMINI_OUTPUT_USD_PER_MILLION", "TAVILY_USD_PER_CREDIT")
    if env.get("RESEARCH_LIVE_ENABLED") != "true" or any(not env.get(key) for key in required):
        raise HTTPException(503, detail="Live research requires approved limits and configured tracing and provider settings.")
    try:
        rates = Rates(*(Decimal(env[key]) for key in required[-3:]))
    except (ValueError, InvalidOperation):
        raise HTTPException(503, detail="Invalid live provider pricing.") from None
    return {key: env[key] for key in required}, rates


async def traced_live_run(run_id, question, settings, rates):
    client = Client(api_key=settings["LANGSMITH_API_KEY"])
    try:
        with tracing_context(enabled=True, project_name=settings["LANGSMITH_PROJECT"], client=client, parent=False):
            async with httpx.AsyncClient() as http:
                providers = WebProviders(http, settings["GEMINI_MODEL"], settings["GEMINI_API_KEY"],
                                         settings["TAVILY_API_KEY"], rates)
                await run_research(run_id, question, providers)
    finally:
        await run_in_threadpool(client.flush)
        await run_in_threadpool(client.close)
