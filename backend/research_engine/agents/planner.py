from pydantic import BaseModel, Field


class Plan(BaseModel):
    questions: list[str] = Field(min_length=3, max_length=5)


async def plan(question, providers):
    output = await providers.generate("planner", 'Return {"questions": [...]} with 3–5 distinct, searchable subquestions.', {"question": question})
    questions = [q.strip() for q in Plan.model_validate(output).questions]
    if not all(questions) or len(set(questions)) != len(questions):
        raise ValueError("Invalid research plan")
    return questions
