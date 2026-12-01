import json
import math
import os
import time
from collections import Counter
from nltk.stem import PorterStemmer
from tokenizer import tokenize_text
from urllib.parse import urldefrag

INDEX_DIR = "index"
stemmer = PorterStemmer()

class SearchEngine:
    def __init__(self):
        with open(os.path.join(INDEX_DIR, "lexicon.json"), encoding="utf-8") as f:
            self.lexicon = json.load(f)

        with open(os.path.join(INDEX_DIR, "docs.json"), encoding="utf-8") as f:
            self.docs = json.load(f)

        try:
            with open(os.path.join(INDEX_DIR, "titles.json"), encoding="utf-8") as f:
                self.titles = {int(doc_id): title for doc_id,title in json.load(f).items()}
        except FileNotFoundError:
            self.titles = None

        self.index_file = open(
            os.path.join(INDEX_DIR, "index.jsonl"),
            "r",
            encoding="utf-8"
        )

    def get_postings(self, term):
        offset = self.lexicon.get(term)

        if offset is None:
            return []

        self.index_file.seek(offset)
        entry = json.loads(self.index_file.readline())
        return entry["p"]

    def search(self, query, top_k=5):
        tokens = tokenize_text(query)
        terms = list(dict.fromkeys(stemmer.stem(t) for t in tokens))

        if not terms:
            return []

        postings_lists = [self.get_postings(term) for term in terms]

        if any(not postings for postings in postings_lists):
            return []

        matching_docs = None

        for postings in postings_lists:
            doc_ids = {posting[0] for posting in postings}

            if matching_docs is None:
                matching_docs = doc_ids
            else:
                matching_docs &= doc_ids

        if not matching_docs:
            return []

        scores = Counter()
        total_docs = len(self.docs)

        for postings in postings_lists:
            df = len(postings)
            idf = math.log((total_docs) / df)

            for doc_id, tf, importance in postings:
                if doc_id in matching_docs:
                    scores[doc_id] += (
                        (1 + math.log(max(tf, 1))) * idf
                        + math.log(1 + importance) * idf
                    )

        if self.titles is not None:
            phrase = " ".join(query.casefold().split())
            for doc_id in scores:
                title = self.titles.get(doc_id)
                if not title:
                    scores[doc_id] *= 0.5
                elif phrase in title:
                    scores[doc_id] *= 2

        results = []
        seen = set()

        for doc_id, score in scores.most_common():
            url, _ = urldefrag(self.docs[str(doc_id)])

            if url in seen:
                continue

            seen.add(url)
            results.append((url, round(score, 4)))

            if len(results) == top_k:
                break

        return results

    def close(self):
        self.index_file.close()

def main():
    engine = SearchEngine()

    print("Search Engine Ready!")
    print("Type 'exit' to quit.")

    try:
        while True:
            query = input("\nEnter query: ").strip()

            if query.lower() == "exit":
                break

            start = time.perf_counter()
            results = engine.search(query)
            elapsed_ms = (time.perf_counter() - start) * 1000


            if not results:
                print(f"No results found. Time elapsed is: ({elapsed_ms:.2f} ms)")
                continue

            print(f"\nTop {len(results)} results. Time elapsed is: ({elapsed_ms:.2f} ms):")

            for i, (url, score) in enumerate(results, 1):
                print(f"{i}. {url}")
                print(f"   Score: {score}")

    finally:
        engine.close()

if __name__ == "__main__":
    main()