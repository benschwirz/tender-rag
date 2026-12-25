import csv

def load_tenders(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))

def filter_by_deadline(tenders, date_from, date_to):
    results = []
    for t in tenders:
        if t["frist"] >= date_from and t["frist"] <= date_to:
            results.append(t)
    return sorted(results, key=lambda t: t["frist"])

if __name__ == "__main__":
    tenders = load_tenders("data/tenders.csv")
    january = filter_by_deadline(tenders, "2027-01-01", "2027-01-31")
    print(len(january))
    for t in january:
        print(t["frist"], "|", t["auftraggeber"], "|", t["titel"])