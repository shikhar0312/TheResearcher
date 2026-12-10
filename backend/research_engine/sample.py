"""Deterministic providers for a fictional library pilot."""
from .providers import Source

QUESTION = "What did the library learn from its evening-hours pilot?"
PASSAGES = {
    "When was the pilot held?": ("Pilot schedule", "The library extended Tuesday opening from 6 pm to 8 pm for six weeks."),
    "How many visits were recorded?": ("Door counter log", "Staff recorded 180 visits during the additional hours."),
    "What did visitors request?": ("Visitor feedback", "Visitors asked for more quiet study tables in the evening."),
}
UNSUPPORTED = "The pilot doubled library membership."


class SampleProviders:
    async def search(self, question):
        title, excerpt = PASSAGES[question]
        return [Source(title=title, excerpt=excerpt)]

    async def generate(self, role, instruction, data):
        if role == "planner":
            return {"questions": list(PASSAGES)}
        if role == "researcher":
            source_id, source = next(iter(data["sources"].items()))
            claims = [{"text": source["excerpt"], "source_id": source_id}]
            if source_id == "1.1":
                claims.append({"text": UNSUPPORTED, "source_id": source_id})
            return {"claims": claims}
        if role == "critic":
            return {"supported": [
                {"index": i, "quote": c["text"]} for i, c in enumerate(data["candidates"])
                if c["text"] in c["source"]["excerpt"]
            ]}
        if role == "writer":
            return {"paragraphs": [[i] for i in range(len(data["approved"]))]}
        raise ValueError("Unknown agent role")
