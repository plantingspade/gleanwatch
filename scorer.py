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
            elif int(row["article_id"]) in article_to_event or any(int(row["article_id"]) in articles for articles in cluster_to_articles.values()):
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

# 

def pairwise():
    article_ids = []
    true_positives = 0
    true_negatives = 0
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
                else:
                    true_negatives += 1

    precision = true_positives / (true_positives + false_positives)
    recall = true_positives / (true_positives + false_negatives)

    print("Pairwise Scores:")
    print(f"Precision: {precision}, Recall: {recall}")
    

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
load_clusterer('fake_clusterer_awkward.csv')
add_singletons_to_clusters()
output_mistakes()
b_cubed()
pairwise()

# —————— CLOSE SQLITE3 CONNECTION ——————
conn.close()