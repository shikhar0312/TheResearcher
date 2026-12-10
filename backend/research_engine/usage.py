"""Per-run provider usage, independent of the admission budget."""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Rates:
    input_per_million: Decimal
    output_per_million: Decimal
    per_search_credit: Decimal

    def __post_init__(self):
        for rate in (self.input_per_million, self.output_per_million, self.per_search_credit):
            if not rate.is_finite() or rate < 0:
                raise ValueError("Prices must be finite and nonnegative")


class Usage:
    def __init__(self, rates: Rates | None):
        self.rates = rates
        self.input_tokens = self.output_tokens = self.search_credits = 0
        self.attempts = self.metered = 0

    def generation(self, metadata):
        prompt = metadata.get("promptTokenCount")
        total = metadata.get("totalTokenCount")
        if type(prompt) is not int or type(total) is not int or not 0 <= prompt <= total:
            return {}
        output = total - prompt
        self.input_tokens += prompt
        self.output_tokens += output
        self.metered += 1
        result = {"input_tokens": prompt, "output_tokens": output, "total_tokens": total}
        if self.rates:
            input_cost = float(prompt * self.rates.input_per_million / 1_000_000)
            output_cost = float(output * self.rates.output_per_million / 1_000_000)
            result.update(input_cost=input_cost, output_cost=output_cost, total_cost=input_cost + output_cost)
        return result

    def search(self, credits):
        if type(credits) is int and credits >= 0:
            self.search_credits += credits
            self.metered += 1

    def summary(self):
        cost = None
        if self.rates and self.attempts == self.metered:
            cost = float((self.input_tokens * self.rates.input_per_million
                          + self.output_tokens * self.rates.output_per_million) / 1_000_000
                         + self.search_credits * self.rates.per_search_credit)
        return {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
                "total_tokens": self.input_tokens + self.output_tokens, "search_credits": self.search_credits,
                "unmetered_attempts": self.attempts - self.metered, "estimated_cost_usd": cost}
