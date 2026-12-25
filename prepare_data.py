import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

# ---------- Einstellungen ----------

XML_ORDNER = Path("data/xml")
CSV_DATEI = Path("data/tenders.csv")
CHUNK_DATEI = Path("data/chunks.jsonl")

MAX_ZEICHEN = 1200      # Ziel-Obergrenze für den Text eines Chunks
MIN_WERT = 10_000       # kleinere Auftragswerte sind Platzhalter (z. B. 0 Euro)

# Von Hand aussortiert, mit Grund
AUSGESCHLOSSEN = {
    "894672": "fast identisch mit 897865",
    "897735": "fast identisch mit 897865",
    "898860": "fast identisch mit 897865",
    "895698": "Breitband", "900146": "Breitband", "900232": "Netzbetrieb",
    "896680": "Medientechnik", "899965": "Verkehrserhebung",
    "898946": "Lizenzkauf", "897751": "Rechenzentrumsfläche",
}

VERFAHREN = {
    "open": "Offenes Verfahren",
    "restricted": "Nichtoffenes Verfahren",
    "neg-w-call": "Verhandlungsverfahren mit Teilnahmewettbewerb",
    "comp-dial": "Wettbewerblicher Dialog",
}

NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "efac": "http://data.europa.eu/p27/eforms-ubl-extension-aggregate-components/1",
    "efbc": "http://data.europa.eu/p27/eforms-ubl-extension-basic-components/1",
}

# ------- Cleaning --------

def text(element, pfad):
    """Text des ersten Treffers, oder "" wenn das Feld fehlt."""
    return (element.findtext(pfad, default="", namespaces=NS) or "").strip()

def bereinigen(s):
    """Entfernt E-Mail-Adressen, Telefonnummern, Namen nach Herr/Frau und doppelte Leerzeichen."""
    s = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[E-Mail entfernt]", s)
    s = re.sub(r"(?i)\b(tel|telefon|fax|telefax|mobil)\b[.:]*\s*\+?[\d\s()/-]{6,}", "[Telefon entfernt] ", s)
    s = re.sub(r"\b(Herrn?|Frau)\s+((Dr|Prof)\.\s+)*[A-ZÄÖÜ][\wäöüß-]+(\s+[A-ZÄÖÜ][\wäöüß-]+)?", "[Name entfernt]", s)
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


# ---------- Bekanntmachung auslesen ----------

def auftraggeber(root):
    """Der Auftraggeber ist nur als Nummer verlinkt (z. B. ORG-0001). Wir suchen den Namen dazu."""
    nummer = text(root, "cac:ContractingParty/cac:Party/cac:PartyIdentification/cbc:ID")
    for org in root.findall(".//efac:Organization/efac:Company", NS):
        if text(org, "cac:PartyIdentification/cbc:ID") == nummer:
            return " ".join(text(org, "cac:PartyName/cbc:Name").split())
    return ""


def frist(root):
    """Gibt (Datum, Art) zurück. Zweistufige Verfahren starten mit einem Teilnahmeantrag."""
    arten = [
        ("Teilnahmeantrag", ".//cac:ParticipationRequestReceptionPeriod/cbc:EndDate"),
        ("Angebot", ".//cac:TenderSubmissionDeadlinePeriod/cbc:EndDate"),
    ]
    for art, pfad in arten:
        daten = [e.text[:10] for e in root.findall(pfad, NS)]
        if daten:
            return min(daten), art
    return "", ""


def metadaten(root, tender_id):
    projekt = root.find("cac:ProcurementProject", NS)
    datum, art = frist(root)
    wert = text(projekt, "cac:RequestedTenderTotal/cbc:EstimatedOverallContractAmount")
    verfahren = text(root, "cac:TenderingProcess/cbc:ProcedureCode")
    return {
        "tender_id": tender_id,
        "titel": bereinigen(text(projekt, "cbc:Name")),
        "auftraggeber": auftraggeber(root),
        "cpv": text(projekt, "cac:MainCommodityClassification/cbc:ItemClassificationCode"),
        "verfahren": VERFAHREN.get(verfahren, verfahren),
        "frist": datum,
        "frist_art": art,
        "wert_eur": float(wert) if wert and float(wert) >= MIN_WERT else None,
        "anzahl_lose": len(root.findall("cac:ProcurementProjectLot", NS)),
        "ted_url": f"https://ted.europa.eu/de/notice/-/detail/{tender_id}",
    }


def abschnitte(root):
    """Liefert (Los, Thema, Liste von Textstücken) für jeden inhaltlichen Teil."""
    projekt = root.find("cac:ProcurementProject", NS)
    yield "alle", "Beschreibung", [text(projekt, "cbc:Description"), text(projekt, "cbc:Note")]

    for los in root.findall("cac:ProcurementProjectLot", NS):
        nr = text(los, "cbc:ID")
        yield nr, "Beschreibung", [text(los, "cac:ProcurementProject/cbc:Description")]

        yield nr, "Eignungskriterien", [
            text(k, "cbc:Description") for k in los.findall(".//efac:SelectionCriteria", NS)
        ]

        kriterien = []
        for k in los.findall(".//cac:SubordinateAwardingCriterion", NS):
            name, beschreibung = text(k, "cbc:Name"), text(k, "cbc:Description")
            zahl = text(k, ".//efbc:ParameterNumeric")
            einheit = {"per-exa": "%", "poi-exa": " Punkte"}.get(text(k, ".//efbc:ParameterCode"), "")
            gewicht = f" (Gewichtung: {zahl}{einheit})" if zahl and einheit else ""
            kriterien.append(f"{name or 'Kriterium'}{gewicht}: {beschreibung}")
        yield nr, "Zuschlagskriterien", kriterien


# ---------- Chunking ----------

def in_chunks(stuecke):
    """Packt Textstücke zusammen, bis MAX_ZEICHEN erreicht ist.

    Getrennt wird nur zwischen Kriterien, Absätzen oder Sätzen, nie mitten im Satz.
    """
    einheiten = []
    for stueck in stuecke:
        stueck = bereinigen(stueck)
        if len(stueck) <= MAX_ZEICHEN:
            einheiten.append(stueck)
            continue
        for absatz in stueck.split("\n"):
            if len(absatz) <= MAX_ZEICHEN:
                einheiten.append(absatz)
            else:
                einheiten.extend(re.split(r"(?<=[.!?;])\s+", absatz))

    chunks, aktuell = [], ""
    for einheit in filter(None, einheiten):
        if aktuell and len(aktuell) + len(einheit) + 1 > MAX_ZEICHEN:
            chunks.append(aktuell)
            aktuell = ""
        aktuell = f"{aktuell}\n{einheit}".strip()
    if aktuell:
        chunks.append(aktuell)
    return chunks


# ---------- Main ----------

def main():
    tenders, chunks = [], []

    for datei in sorted(XML_ORDNER.glob("*.xml")):
        tender_id = datei.stem                      # "902855-2026"
        if tender_id.split("-")[0] in AUSGESCHLOSSEN:
            continue
        root = ET.parse(datei).getroot()
        meta = metadaten(root, tender_id)
        tenders.append(meta)

        schon_gesehen = set()                       # gleiche Texte nur einmal speichern
        nummer = 0
        for los, thema, stuecke in abschnitte(root):
            for inhalt in in_chunks(stuecke):
                if inhalt in schon_gesehen:
                    continue
                schon_gesehen.add(inhalt)
                nummer += 1
                chunks.append({
                    "chunk_id": f"{tender_id}-{nummer:02d}",
                    "los": los,
                    "thema": thema,
                    # Titel und Auftraggeber voranstellen, damit der Abschnitt allein verständlich ist
                    "text": f"{meta['titel']} | {meta['auftraggeber']} | {thema}\n{inhalt}",
                    **meta,
                })

    # utf-8-sig und Semikolon: So zeigt auch ein deutsches Excel Umlaute und Spalten richtig an
    with CSV_DATEI.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=tenders[0].keys(), delimiter=";")
        writer.writeheader()
        writer.writerows(tenders)

    with CHUNK_DATEI.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"{len(tenders)} Ausschreibungen -> {CSV_DATEI}")
    print(f"{len(chunks)} Textabschnitte  -> {CHUNK_DATEI}")


if __name__ == "__main__":
    main()
