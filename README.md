# Ausschreibungs-Assistent

Ein RAG-Tool, mit dem IT-Firmen öffentliche Ausschreibungen in Deutschland auf Deutsch durchsuchen können. Es beantwortet Fragen zu Anforderungen, Zuschlagskriterien und Fristen und verlinkt bei Textfragen die Quelle.

## Das Problem

Öffentliche Auftraggeber schreiben laufend IT-Projekte aus. Für IT-Firmen ist es aber aufwendig, die passenden zu finden:

- **Lange, formale Texte:** Ob sich eine Bewerbung lohnt, steht oft verteilt in Beschreibung, Eignungs- und Zuschlagskriterien.
- **Andere Begriffe:** Wer nach „Cookie-Banner“ sucht, findet keine Ausschreibung für eine „Consent Management Platform“.
- **Feste Fristen:** Wer eine Frist übersieht, ist raus.

Das Tool hilft bei der ersten Auswahl: **Welche Ausschreibungen passen zu uns, was wird verlangt, und bis wann müssen wir uns melden?** Die Bewerbung selbst läuft weiterhin über das jeweilige Vergabeportal.

**Beispielfragen**

- Wer möchte eine KI-Plattform einführen?
- Wie stark zählt der Preis bei der BAHN-BKK?
- Welche Fristen enden in den nächsten zwei Wochen?

## Die Daten

- **Quelle:** Auftragsbekanntmachungen von [TED](https://ted.europa.eu), dem Ausschreibungsportal der EU
- **Umfang:** 40 deutsche IT-Ausschreibungen, zerlegt in 336 Textabschnitte
- **Auswahl:** 50 Bekanntmachungen heruntergeladen, 10 aussortiert (fast identisch oder thematisch unpassend)
- **Stand:** Dezember 2026, die letzte Frist endet am 12. Februar 2027

Die XML-Originale sind nicht im Repo, weil sie Kontaktdaten von Personen enthalten.

## So funktioniert es

```mermaid
flowchart TD
    A[Frage] --> B{Router}
    B -->|Fristen in einem Zeitraum| C[Filter auf tenders.csv]
    B -->|alle anderen Fragen| D[Textsuche in chunks.jsonl]
    C --> E[Liste, nach Frist sortiert]
    D --> F[Die 3 ähnlichsten Abschnitte]
    F --> G[Sprachmodell]
    G --> H[Antwort mit Quellen]
```

1. **Aufbereiten:** Die XML-Dateien werden nach Thema getrennt (Beschreibung, Eignungskriterien, Zuschlagskriterien) und in Abschnitte von höchstens 1.200 Zeichen geteilt. Jeder Abschnitt behält Metadaten wie Auftraggeber und Frist.
2. **Entscheiden:** Ein Sprachmodell erkennt, ob nach Fristen in einem Zeitraum oder nach Inhalten gefragt wird.
3. **Suchen oder filtern:** Inhalte werden über Embeddings gesucht, Fristen direkt in der Tabelle gefiltert.
4. **Antworten:** Das Sprachmodell soll nur die gefundenen Abschnitte nutzen und Quellen nennen. Findet es nichts, soll es das sagen.

**Technik:** Python, `multilingual-e5-base` für Embeddings, `gpt-5.4-mini` für Router und Antworten, Streamlit für die Oberfläche

## Projektaufbau

```
tender-rag/
├── data/
│   ├── tenders.csv        eine Zeile pro Ausschreibung
│   ├── chunks.jsonl       Textabschnitte mit Metadaten
│   └── testfragen.json    Testfragen mit erwarteter Ausschreibung
├── prepare_data.py        macht aus den XML-Dateien die CSV und die Abschnitte
├── search.py              Embeddings, Suche und Auswertung
├── filters.py             Filter nach Fristen
├── rag.py                 Router, Prompt und Antwort
└── app.py                 Oberfläche mit Streamlit
```

## Starten

Voraussetzungen: [uv](https://docs.astral.sh/uv/) und ein OpenAI-API-Key.

```bash
git clone https://github.com/benschwirz/tender-rag.git
cd tender-rag
uv sync
```

Eine Datei `.env` im Projektordner anlegen:

```
OPENAI_API_KEY=dein-key
```

App starten:

```bash
uv run --env-file .env streamlit run app.py
```

Beim ersten Start wird das Embedding-Modell heruntergeladen (gut 1 GB).

## Ergebnisse

| Test | Ergebnis |
|---|---|
| Richtige Ausschreibung und richtiges Thema unter den ersten 3 Treffern | 7 von 8 |

Das ist ein erster Ausgangswert. Acht Fragen sind noch zu wenig für eine belastbare Aussage. Gemessen wird bisher nur die Suche, nicht der Router oder die Antworten.

**Nicht gefunden:** „Wer braucht ein Tool für Cookie-Banner auf Webseiten?“ Die passende Ausschreibung landete auf Platz 10.

## Was schiefging

**Problem:** Auf die Frage „Was läuft in den nächsten zwei Wochen ab?“ antwortete das Tool, es laufe nichts ab. Tatsächlich standen zwei Fristen an.

**Ursache:** Die Frage ging an die Textsuche. Das Sprachmodell sah dadurch nur drei Abschnitte und kannte das heutige Datum nicht.

**Lösung:** Der Router bekam ein Beispiel für relative Zeiträume. Seitdem geht die Frage an den Filter, der alle 40 Ausschreibungen prüft.

## Grenzen

- Die Daten sind eine Momentaufnahme und werden nicht automatisch aktualisiert.
- Durchsucht werden nur die Bekanntmachungen, nicht die vollständigen Vergabeunterlagen.
- Fragen wie „Wer sucht ...?“ können Treffer übersehen, weil nur drei Abschnitte an das Sprachmodell gehen.
- Hat eine Ausschreibung mehrere Lose, wird nur die früheste Frist angezeigt.
- Antworten können Fehler enthalten. Verbindlich ist immer die Originalbekanntmachung.

## Nächste Schritte

- [ ] Mehr Testfragen, auch für Router und Antworten
- [ ] Reranking testen und mit dem Ausgangswert vergleichen
- [ ] Online-Demo

## Hinweis zu KI

Dieses Projekt ist mit Unterstützung von Claude (Anthropic) entstanden, unter anderem bei der Datenaufbereitung, den ersten Testfragen, dem Code und dieser README.
