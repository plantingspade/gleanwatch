import spacy

nlp = spacy.load("en_core_web_sm")
ruler = nlp.add_pipe("entity_ruler", before="ner", config={"phrase_matcher_attr": "LOWER"})

entities = {} # key: label, value: entities
label = None # label currently in focus

# gazetteer
with open('russia_ukraine_war_list.txt', 'r') as file:
    for line in file:
        line = line.strip()
        if line == "" or line.startswith('#'): # blank lines and sub-headers
            continue
        if line.startswith('['): # headers
            label = line[1:-1]
        else:
            entities.setdefault(label, []).append(line)

# gazetteer patterns
patterns = []
for label, entity in entities.items():
    for ent in entity:
        if ent.isalpha() and ent.isupper():
            pattern = [{"ORTH": ent}] # acronyms are case-sensitive, so "HUR" or "EW" don't match lowercase word
        else:
            pattern = ent # matched case-insensitively
        patterns.append({"label": label, "pattern": pattern})

# rules
ORDINAL = {"TEXT": {"REGEX": r"^\d+(st|nd|rd|th)$"}}  # 1st, 2nd, 3rd...
UNIT_TYPE = {"LOWER": {"IN": ["brigade", "regiment", "battalion", "corps", "division", "army"]}}

RULES = [
    # 47th Brigade, 3rd Separate Assault Brigade, 1st Guards Tank Army
    {"label": "MIL_UNIT", "pattern": [
        ORDINAL,
        {"LOWER": {"IN": ["separate", "guards", "assault", "mechanised", "mechanized",
                          "motor", "rifle", "tank", "airborne", "air", "marine",
                          "combined", "arms"]}, "OP": "*"},
        UNIT_TYPE,
    ]},
    
    # Designations not in the list, e.g. Su-35, Kh-59, S-500
    {"label": "WEAPON", "pattern": [
        {"TEXT": {"REGEX": r"^(Su|Tu|MiG|Kh|S|T)-\d+[A-Z0-9]*$"}}
    ]},
]

ruler.add_patterns(patterns + RULES)

# test
text = ("Russia launched Shahed drones and a Kh-59 at Kharkiv, while the "
        "47th Mechanised Brigade held the front line near Pokrovsk. "
        "NATO discussed security guarantees and a Su-35 was reported lost.")

for ent in nlp(text).ents:
    print(ent.text, ent.label_)