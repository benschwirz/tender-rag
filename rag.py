from openai import OpenAI
from search import search

MODEL = "gpt-5.4-mini"
client = OpenAI()

INSTRUCTIONS = """Du beantwortest Fragen zu öffentlichen Ausschreibungen.
Antworte kurz und nur auf das, was gefragt wurde.
Nutze nur die Informationen aus dem Kontext.
Nenne nach jeder Aussage die Quelle, z. B. [1].
Steht die Antwort nicht im Kontext, sag nur: "Dazu finde ich nichts in den Ausschreibungen."
"""

def build_context(results):
    context = "\n\n".join(f"[{i + 1}] Frist: {c['frist']} (Art: {c['frist_art']})\n{c['text']}" for i, c in enumerate(results))
    return context

def answer(question, k=3):
    results = search(question, k)
    prompt = f"Kontext:\n{build_context(results)}\n\nFrage: {question}"
    response = client.responses.create(model=MODEL, instructions=INSTRUCTIONS, input=prompt)
    return response.output_text, results

if __name__ == "__main__":
    questions = [
        "Wie stark zählt der Preis bei der BAHN-BKK?",
        "Bis wann läuft die Frist bei der BAHN-BKK?",
        "Wer sucht einen Caterer für die Betriebskantine?",
    ]
    for q in questions:
        text, sources = answer(q)
        print("\nFRAGE:", q)
        print(text)
        for i, s in enumerate(sources, start=1):
            print(f"[{i}] {s['auftraggeber']} | {s['thema']} | {s['ted_url']}")