import spacy

# Load spaCy English model
nlp = spacy.load("en_core_web_sm")

def extract_entities(text: str):
    """
    Extract named entities from text.
    Returns a list of dicts: [{'text': ..., 'label': ...}, ...]
    """
    doc = nlp(text)
    entities = []
    for ent in doc.ents:
        entities.append({
            'text': ent.text,
            'label': ent.label_
        })
    return entities

# Example usage
if __name__ == "__main__":
    sample = "Apple was founded by Steve Jobs in California. Microsoft is based in Redmond."
    print(extract_entities(sample))