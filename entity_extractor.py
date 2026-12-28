import spacy
from spacy.matcher import PhraseMatcher

nlp = spacy.load("en_core_web_sm")
matcher = PhraseMatcher(nlp.vocab, attr="LOWER")

# gazateer

entities = {} # key: label, value: entities
label = None # label currently in focus

with open('russia_ukraine_war_list.txt', 'r') as file:
    for line in file:
        line.strip()
        if line == "" or line.startswith('#'): # blank lines and sub-headers
            continue
        if line.startswith('['): # headers
            label = line[1:-1]
        else:
            entities.setdefault(label, []).append(line)

for label, entity in entities.items():
    matcher.add(label, list(nlp.pipe(entity)))