import asyncio

from pydantic import BaseModel

from ..limits import BudgetExceeded, ProviderFailure


class Claim(BaseModel):
    text: str
    source_id: str


class Findings(BaseModel):
    claims: list[Claim]


async def research(questions, providers):
    slots = asyncio.Semaphore(3)

    async def collect(index, question):
        bundle = {"question": question, "sources": {}, "claims": []}
        async with slots:
            try:
                sources = {
                    f"{index}.{i}": source.model_dump(mode="json")
                    for i, source in enumerate(await providers.search(question), 1)
                }
                bundle["sources"] = sources
                output = await providers.generate(
                    "researcher", 'Return {"claims":[{"text":"one factual sentence","source_id":"source ID"}]} using supplied passages.',
                    {"question": question, "sources": sources},
                )
                bundle["claims"] = [c.model_dump() for c in Findings.model_validate(output).claims
                                    if c.source_id in sources and c.text.strip()]
            except (BudgetExceeded, ProviderFailure) as error:
                bundle["issue"] = str(error)
            except ValueError:
                bundle["issue"] = "Invalid researcher response."
        return bundle

    return await asyncio.gather(*(collect(i, q) for i, q in enumerate(questions, 1)))
