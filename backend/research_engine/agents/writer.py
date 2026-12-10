from pydantic import BaseModel, Field, StrictInt


class Outline(BaseModel):
    paragraphs: list[list[StrictInt]] = Field(default_factory=list)


async def write(question, approved, providers):
    output = await providers.generate(
        "writer", 'Compose a concise report by selecting and ordering approved claim sentences into paragraphs. Return {"paragraphs":[[0,1],[2]]} using zero-based claim indices. Use only supplied indices.',
        {"question": question, "approved": approved},
    )
    return render_report(approved, Outline.model_validate(output).paragraphs)


def render_report(approved, groups):
    paragraphs = []
    sources = {}
    seen = set()
    for group in groups:
        paragraph = []
        for index in group:
            if index < 0 or index >= len(approved):
                raise ValueError("Writer cited an unreviewed claim")
            if index in seen:
                continue
            seen.add(index)
            claim = approved[index]
            source_id = claim["source_id"]
            sources.setdefault(source_id, claim["source"])
            paragraph.append({"text": claim["text"], "source_id": source_id, "quote": claim["quote"]})
        if paragraph:
            paragraphs.append(paragraph)
    if approved and not paragraphs:
        raise ValueError("Writer omitted all approved evidence")
    return {"paragraphs": paragraphs, "sources": sources}
