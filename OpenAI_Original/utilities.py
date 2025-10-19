def load_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def load_csv(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return csv.DictReader(f)

