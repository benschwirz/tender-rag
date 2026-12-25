from openai import OpenAI
from search import search
from datetime import date, timedelta
from filters import load_tenders, filter_by_deadline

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

tenders = load_tenders("data/tenders.csv")
today = date.today()
in_7_days = today + timedelta(days=7)

ROUTER = f"""Heute ist der {date.today().isoformat()}.
Entscheide, wie eine Frage zu Ausschreibungen beantwortet wird. Antworte mit genau einer Zeile.
Wird nach allen Ausschreibungen mit Frist in einem Zeitraum gefragt: FRIST: <von> <bis>
Bei allen anderen Fragen: SUCHE

Beispiele:
Welche Fristen enden im Februar 2027? -> FRIST: 2027-02-01 2027-02-28
Bis wann läuft die Frist bei der BAHN-BKK? -> SUCHE
Welche Fristen enden in den nächsten 7 Tagen? -> FRIST: {today} {in_7_days}
"""

def decide(question):
    response = client.responses.create(model=MODEL, instructions=ROUTER, input=question)
    return response.output_text.strip()

def ask(question):
    decision = decide(question)
    print("Entscheidung:", decision)
    if decision.startswith("FRIST:"):
        parts = decision.split()
        result = filter_by_deadline(tenders, parts[1], parts[2])
        lines = [f"{t['frist']} | {t['auftraggeber']} | {t['titel']}" for t in result]
        return f"{len(result)} Ausschreibungen gefunden:\n" + "\n".join(lines)
    else:
        text, sources = answer(question)
        for i, s in enumerate(sources, start=1):
            text += f"\n[{i}] {s['auftraggeber']} | {s['ted_url']}"
        return text

if __name__ == "__main__":
    questions = [
        "Welche Ausschreibungen haben eine Frist im Januar?",
        "Was läuft in den nächsten zwei Wochen ab?",
        "Bis wann läuft die Frist bei der BAHN-BKK?",
        "Wer möchte eine KI-Plattform einführen?",
    ]
    for q in questions:
        print("\nFRAGE:", q)
        print(ask(q))