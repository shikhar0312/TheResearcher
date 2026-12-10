from pydantic import BaseModel, Field


class Verdict(BaseModel):
    index: int = Field(strict=True, ge=0)
    quote: str


class Review(BaseModel):
    supported: list[Verdict]


async def review(bundles, providers):
    candidates = [
        {**claim, "source": bundle["sources"][claim["source_id"]]}
        for bundle in bundles for claim in bundle["claims"]
    ]
    output = await providers.generate(
        "critic", 'Check each claim against its cited excerpt. Return {"supported":[{"index":0,"quote":"exact supporting passage"}]}. Use zero-based indices. Omit weak, contradicted or unsupported claims.',
        {"candidates": candidates},
    )
    approved = {}
    for verdict in Review.model_validate(output).supported:
        if verdict.index < len(candidates):
            claim = candidates[verdict.index]
            quote = verdict.quote.strip()
            if quote and quote in claim["source"]["excerpt"]:
                approved[verdict.index] = {**claim, "quote": quote}
    return list(approved.values())
