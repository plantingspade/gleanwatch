import csv
import sqlite3



# —————— METHOD TO CHECK IF ARTICLE EXISTS IN DATABASE ——————

def article_exists(article_id):
    cursor.execute("SELECT id FROM articles WHERE id = ?", (article_id,))
    return cursor.fetchone() is not None


# —————— METHOD TO LOAD HAND-LABELLED ARTICLES ——————

def load_articles(filename):
    with open(filename, 'r') as file:
        csvreader = csv.DictReader(file)
        for row in csvreader:
            
            # Crash if article not in frozen_rss.db
            if not article_exists(row["article_id"]):
                raise ValueError(f"Article ID {row['article_id']} not found in frozen_rss.db")
            
            # Skip rows with empty event_id
            elif row["event_id"] == "": 
                continue

            # Crash if duplicate article_id
            elif int(row["article_id"]) in article_to_event or any(int(row["article_id"]) in articles for articles in cluster_to_articles.values()):
                raise ValueError(f"Article ID {row['article_id']} already exists in event dictionaries")

            # "No event" = singleton
            elif row["event_id"] == "No event":
                unique_id = f"singleton-{row['article_id']}" # "No event" does not equal another "No event"
                event_to_articles[unique_id] = [int(row["article_id"])]
                article_to_event[int(row["article_id"])] = unique_id

            # Add article to new event
            elif row["event_id"] not in event_to_articles.keys():
                event_to_articles[row["event_id"]] = [int(row["article_id"])] # Add new event to dictionary
                article_to_event[int(row["article_id"])] = row["event_id"] # Add article to new event in dictionary

            # Add article to existing event
            elif row["event_id"] in event_to_articles.keys():
                event_to_articles[row["event_id"]].append(int(row["article_id"])) # Add article to existing event in dictionary
                article_to_event[int(row["article_id"])] = row["event_id"] # Add article to existing event in dictionary


# —————— METHOD TO LOAD CLUSTERER ——————

def load_clusterer(filename):
    with open(filename, 'r') as file:
        csvreader = csv.DictReader(file)
        for row in csvreader:

            # Crash if article not in frozen_rss.db
            if not article_exists(row["article_id"]):
                raise ValueError(f"Article ID {row['article_id']} not found in frozen_rss.db")

            # Skip rows with empty cluster_id
            elif row["cluster_id"] == "":
                continue

            # Crash if duplicate article_id
            elif int(row["article_id"]) in article_to_cluster.keys() or any(int(row["article_id"]) in articles for articles in cluster_to_articles.values()):
                raise ValueError(f"Article ID {row['article_id']} already exists in event dictionaries")

            # Skip articles not in hand-labelled articles
            elif int(row["article_id"]) not in article_to_event.keys(): 
                continue

            # Add article to new cluster
            elif row["cluster_id"] not in cluster_to_articles.keys():
                cluster_to_articles[row["cluster_id"]] = [int(row["article_id"])] # Add new cluster to dictionary
                article_to_cluster[int(row["article_id"])] = row["cluster_id"] # Add article to new cluster in dictionary

            # Add article to existing cluster
            elif row["cluster_id"] in cluster_to_articles.keys():
                cluster_to_articles[row["cluster_id"]].append(int(row["article_id"])) # Add article to existing cluster in dictionary
                article_to_cluster[int(row["article_id"])] = row["cluster_id"] # Add article to existing cluster in dictionary


# —————— METHOD TO ADD SINGLETONS TO CLUSTERS ——————

def add_singletons_to_clusters():
    for article_id in article_to_event:
        if article_id not in article_to_cluster.keys():
            unique_id = f"not_in_cluster-{article_id}"
            cluster_to_articles[unique_id] = [article_id]
            article_to_cluster[article_id] = unique_id


# —————— METHOD TO OUTPUT LIST OF MISTAKES ——————

def output_mistakes():
    article_ids = []
    for article_id in article_to_event:
        article_ids.append(article_id)

    with open('mistakes.csv', 'w') as file:
        writer = csv.writer(file)
        # headers
        writer.writerow(["mistake_type", "article_a", "article_b", "title_a", "title_b", "event_id", "other_event_id", "cluster_id", "other_cluster_id"])
        
        for index, article_id in enumerate(article_ids):

            for other_article_id in article_ids[index + 1:]:
                event_id = article_to_event[article_id]
                other_event_id = article_to_event[other_article_id]
                cluster_id = article_to_cluster[article_id]
                other_cluster_id = article_to_cluster[other_article_id]

                article_title = cursor.execute("SELECT title FROM articles WHERE id = ?", (article_id,)).fetchone()[0]
                other_article_title = cursor.execute("SELECT title FROM articles WHERE id = ?", (other_article_id,)).fetchone()[0]

                if event_id == other_event_id:
                    if cluster_id != other_cluster_id: # missed pair
                        writer.writerow(["missed_pair", article_id, other_article_id, article_title, other_article_title, event_id, other_event_id, cluster_id, other_cluster_id])
                else:
                    if cluster_id == other_cluster_id: # wrongly merged
                        writer.writerow(["wrongly_merged", article_id, other_article_id, article_title, other_article_title, event_id, other_event_id, cluster_id, other_cluster_id])



# —————— B-CUBED ——————

# —————— EXPLANATION ——————

# For each hand-labelled article, compare:
#    - it's true event (from hand_labelled_articles.csv)
#    - the cluster the clusterer put it in
#
# Precision:
# Of the articles in its cluster, what fraction are in its true event?
#
# Recall: 
# Of the articles in its true event, what fraction are in its cluster?
#
# F1:
# Combines precision and recall into a single score
#
# The final scores are the average of all labelled articles

def b_cubed():
    precision_scores = []
    recall_scores = []

    for key, value in article_to_event.items():

        true_event_articles = set()
        cluster_articles = set()

        for article_id in event_to_articles[value]:
            true_event_articles.add(article_id)

        cluster_id = article_to_cluster[key]
        for article_id in cluster_to_articles[cluster_id]:
            cluster_articles.add(article_id)

        overlap = true_event_articles.intersection(cluster_articles)

        precision = len(overlap) / len(cluster_articles)
        recall = len(overlap) / len(true_event_articles)

        precision_scores.append(precision)
        recall_scores.append(recall)

    precision = sum(precision_scores) / len(precision_scores)
    recall = sum(recall_scores) / len(recall_scores)
    f1 = 2 * precision * recall / (precision + recall)

    print("B-Cubed Scores:")
    print(f"F1: {f1}, Precision: {precision}, Recall: {recall}")


# —————— PAIRWISE ——————

# —————— EXPLANATION ——————

# For each pair of hand-labelled articles:
#    - are they in the same true event?
#    - are they in the same cluster?
#
# A pair is:
#    - True positive: same event, same cluster (correctly grouped)
#    - False positive: different events, same cluster (wrongly merged)
#    - False negative: same event, different clusters (missed)
#    - True negatives aren't used here
#
# Precision:
# Of the pairs the clusterer grouped together, what fraction are truly
# the same event?
#
# Recall:
# Of the pairs that are truly the same event, what fraction did the
# clusterer group together?

def pairwise():
    article_ids = []
    true_positives = 0
    false_positives = 0
    false_negatives = 0
    for article_id in article_to_event:
        article_ids.append(article_id)

    for index, article_id in enumerate(article_ids):
        for other_article_id in article_ids[index + 1:]:
            event_id = article_to_event[article_id]
            other_event_id = article_to_event[other_article_id]
            cluster_id = article_to_cluster[article_id]
            other_cluster_id = article_to_cluster[other_article_id]

            if event_id == other_event_id:
                if cluster_id == other_cluster_id:
                    true_positives += 1
                else:
                    false_negatives += 1
            else:
                if cluster_id == other_cluster_id:
                    false_positives += 1
    try:
        precision = true_positives / (true_positives + false_positives)
        recall = true_positives / (true_positives + false_negatives)
    except ZeroDivisionError:
        precision = 0
        recall = 0

    print("Pairwise Scores:")
    print(f"Precision: {precision}, Recall: {recall}")
    

# —————— PER-EVENT ——————

# —————— EXPLANATION ——————

# This is a diagnostic metric. It shows which specific events the clusterer
# breaks apart.
#
# For each event with at least 2 articles ("No event" articles and
# single-article events have no pairs, so they are skipped):
#    - total pairs = n * (n - 1) / 2, where n is the number of articles in the event
#    - pairs together = for each cluster holding k of the event's articles,
#      k * (k - 1) / 2, added up across clusters
#
# Recall:
# = pairs together / total pairs (0 to 1)
#    - 1.0: the whole event ended up in one cluster
#    - 0.0: every article in the event was in a different cluster
#
# Note: this ignores precision. One giant cluster scores 1.0 for every event,
# so read it alongside B-cubed and pairwise precision.

def per_event():
    true_positives = 0
    false_negatives = 0

    with open('per_event.csv', 'w') as file:
        writer = csv.writer(file)
        # headers
        writer.writerow(["event_id", "article count", "recall"])

        for event_id, article_ids in event_to_articles.items():
            cluster_counts = {}  # key: cluster_id, value: how many of this event's articles are in it

            numerator = 0
            denominator = 0

            if isinstance(event_to_articles[event_id], (list, tuple, set)) and len(event_to_articles[event_id]) > 1:
                n = len(event_to_articles[event_id])
                denominator = n * (n - 1) / 2

                for article_id in article_ids:
                    cluster_id = article_to_cluster[article_id]

                    if cluster_id in cluster_counts:
                        cluster_counts[cluster_id] += 1
                    else:
                        cluster_counts[cluster_id] = 1

                for cluster_id, count in cluster_counts.items():
                    numerator += count * (count - 1) / 2

                recall = numerator / denominator
                writer.writerow([event_id, len(article_ids), recall])

    # Sort CSV by recall in ascending order
    with open('per_event.csv', 'r') as file:
        reader = csv.reader(file)
        header = next(reader)

        sorted_rows = sorted(reader, key=lambda row: float(row[2]))

    with open('per_event.csv', 'w') as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(sorted_rows)

    print("Per-Event Scores:")
    print("See per_event.csv for scores")


# —————— DICTIONARIES ——————

event_to_articles = {} # key: event_id, value: article_id(s)
cluster_to_articles = {} # key: cluster_id, value: article_id(s)

article_to_event = {} # key: article_id, value: event_id
article_to_cluster = {} # key: article_id, value: cluster_id

# article_id is the id in frozen_rss.db (articles)



# —————— START SQLITE3 CONNECTION ——————
conn = sqlite3.connect('frozen_rss.db')
cursor = conn.cursor()

load_articles('hand_labelled_articles.csv')
load_clusterer('fake_clusterer_full.csv')
add_singletons_to_clusters()
output_mistakes()
b_cubed()
pairwise()
per_event()

# —————— CLOSE SQLITE3 CONNECTION ——————
conn.close()