# Extracted from scifact/verisci/evaluate/lib/metrics.py @ 68b98a56d93e0f9da0d2aab4e6c3294699a0f72e
# Modified module: selected functions only, reduced imports. See licenses/.


def safe_divide(num, denom):
    if denom == 0:
        return 0
    else:
        return num / denom


def compute_f1(counts, difficulty=None):
    correct_key = "correct" if difficulty is None else f"correct_{difficulty}"
    precision = safe_divide(counts[correct_key], counts["retrieved"])
    recall = safe_divide(counts[correct_key], counts["relevant"])
    f1 = safe_divide(2 * precision * recall, precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1}


def contains_evidence(predicted, gold):
    # If any of gold are contained in predicted, we're good.
    for gold_rat in gold:
        if gold_rat.issubset(predicted):
            return True
    # If we get to the end, didn't find one.
    return False
