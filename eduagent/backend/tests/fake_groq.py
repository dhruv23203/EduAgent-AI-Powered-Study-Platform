"""Stands in for Groq in tests: same request and response shapes, predictable content."""

import json
import re

WRONG_KEY_NUMBER = 3  # the checker disagrees with this question, so it must be dropped


def content_for(payload: dict) -> str:
    system = payload["messages"][0]["content"]
    last = payload["messages"][-1]["content"]
    prompt = last if isinstance(last, str) else last[0]["text"]
    if "list of topics" in system:
        return json.dumps(
            {
                "title": "Biology",
                "topics": [
                    {"name": "Cell Biology", "difficulty": "Medium", "weight": 5, "subtopics": [{"name": "Organelles", "focus": ["Explain what mitochondria do"]}, {"name": "Cell Division", "focus": ["Order the stages of mitosis"]}]},
                    {"name": "Genetics", "difficulty": "Hard", "weight": 9, "subtopics": [{"name": "DNA Replication", "focus": ["Explain semi-conservative replication"]}, {"name": "Inheritance", "focus": ["Solve a dihybrid cross"]}]},
                ],
            }
        )
    if "multiple-choice" in system:
        topic = re.search(r"Topic: (.*)", prompt).group(1)
        start = prompt.count("\n- ") * 7 + 10
        words = ["enzyme", "membrane", "ribosome", "nucleus", "vacuole", "plasmid", "codon", "allele", "spindle", "cytosol"]
        return json.dumps(
            {
                "questions": [
                    {
                        "question": f"In {topic}, which statement about the {word} is right for case {start + number}?",
                        "correct": f"RIGHT {word} fact {start + number}",
                        "wrong": [f"{word} mistake {letter}{start + number}" for letter in "xyz"],
                        "explanation": f"The {word} works this way because of its structure.",
                    }
                    for number, word in enumerate(words)
                ]
            }
        )
    if "checking an exam paper" in system:
        answers = []
        for block in prompt.split("\n\n"):
            number = int(block.split(".")[0])
            letter = re.search(r"^([A-D])\) RIGHT", block, re.M).group(1)
            answers.append({"number": number, "answer": "none" if number == WRONG_KEY_NUMBER else letter})
        return json.dumps({"answers": answers})
    if "quiz results" in system:
        topic = re.search(r"Results:\n(.*?):", prompt).group(1)
        return json.dumps({"insight": "Most misses mix up structure and function.", "feedback": [{"topic": topic, "diagnosis": "You confuse similar parts.", "next_steps": ["Draw and label a cell from memory.", "Redo the missed questions tomorrow."]}]})
    if "Transcribe" in system:
        return "Unit 1: Cell structure\nUnit 2: Genetics and inheritance"
    return "**Mitochondria** release energy from glucose.\n\n1. Glucose is broken down.\n2. ATP is made.\n\n```python\nprint('ATP')\n```"
