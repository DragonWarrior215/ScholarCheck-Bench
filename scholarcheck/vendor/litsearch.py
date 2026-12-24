# Extracted from LitSearch/utils/utils.py @ f194db48ab8e1180bf6be09ac33034d9265f5fd4
# Modified module: selected functions only, reduced imports. See licenses/.
from typing import List

def calculate_recall(retrieved: List[int], relevant_docs: List[int]) -> float:
    num_relevant_retrieved = len(set(retrieved).intersection(set(relevant_docs)))
    num_relevant = len(relevant_docs)
    recall = num_relevant_retrieved / num_relevant if num_relevant > 0 else 0
    return recall
