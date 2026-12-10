"""Per-run admission control. Reservations survive failed or ambiguous attempts."""
import asyncio
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class Limits:
    searches: int = 5
    tokens: int = 24_000
    daily_runs: int = 3
    output_tokens: int = 1024
    retries: int = 2
    attempt_seconds: float = 8
    step_seconds: float = 35
    backoff_seconds: float = 0.25


class BudgetExceeded(Exception):
    pass


class ProviderFailure(Exception):
    pass


class BudgetedProviders:
    def __init__(self, provider, limits: Limits):
        self.provider = provider
        self.limits = limits
        self.searches = self.tokens = 0
        self.stop_reason = ""

    def reserve(self, searches=0, tokens=0):
        # One event loop per run. Check and increment together, without an await.
        if self.searches + searches > self.limits.searches:
            self.stop_reason = "Search limit reached."
        elif self.tokens + tokens > self.limits.tokens:
            self.stop_reason = "Token limit reached."
        if self.stop_reason:
            raise BudgetExceeded(self.stop_reason)
        self.searches += searches
        self.tokens += tokens

    async def attempt(self, operation, label):
        for attempt in range(self.limits.retries + 1):
            self.reserve()
            try:
                async with asyncio.timeout(self.limits.attempt_seconds):
                    return await operation()
            except httpx.HTTPStatusError as error:
                code = error.response.status_code
                if code not in (408, 429) and not 500 <= code < 600:
                    raise ProviderFailure(f"{label} was rejected by the provider.") from error
                reason = f"returned HTTP {code}"
            except (TimeoutError, httpx.TimeoutException):
                reason = "timed out"
            except httpx.TransportError:
                reason = "lost its connection"
            if attempt == self.limits.retries:
                raise ProviderFailure(f"{label} {reason} after {attempt + 1} attempts.")
            await asyncio.sleep(self.limits.backoff_seconds * 2**attempt)

    async def search(self, question):
        async def dispatch():
            self.reserve(searches=1)
            return await self.provider.search(question)
        return await self.attempt(dispatch, "Search")

    async def generate(self, role, instruction, data):
        async def dispatch():
            count = await self.provider.count_input(role, instruction, data)
            if type(count) is not int or count < 0:
                raise ProviderFailure("Provider returned an invalid token count.")
            self.reserve(tokens=count + self.limits.output_tokens)
            return await self.provider.generate(role, instruction, data, max_output_tokens=self.limits.output_tokens)
        return await self.attempt(dispatch, role.capitalize())
