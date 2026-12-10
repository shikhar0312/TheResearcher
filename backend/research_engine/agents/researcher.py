import asyncio

from pydantic import BaseModel


class Claim(BaseModel):
    text: str
    source_id: str


class Findings(BaseModel):
    claims: list[Claim]


async def research(questions, providers):
    slots = asyncio.Semaphore(3)

    async def investigate(index, question):
        async with slots:
            sources = {
                f"{index}.{i}": source.model_dump(mode="json")
                for i, source in enumerate(await providers.search(question), 1)
            }
            output = await providers.generate(
                "researcher", 'Return {"claims":[{"text":"one factual sentence","source_id":"source ID"}]} using supplied passages.',
                {"question": question, "sources": sources},
            )
            claims = [c.model_dump() for c in Findings.model_validate(output).claims if c.source_id in sources and c.text.strip()]
            return {"question": question, "sources": sources, "claims": claims}

    return await asyncio.gather(*(investigate(i, q) for i, q in enumerate(questions, 1)))
