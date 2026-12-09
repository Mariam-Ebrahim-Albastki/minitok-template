
from __future__ import annotations


def train_bpe(corpus: str, num_merges: int) -> list[tuple[str, str]]:
    tokens = list(corpus)
    merges = []

    for _ in range(max(0, num_merges)):
        pair_counts = {}

        for i in range(len(tokens) - 1):
            pair = (tokens[i], tokens[i + 1])
            pair_counts[pair] = pair_counts.get(pair, 0) + 1

        if not pair_counts:
            break

        best_pair = min(
            pair_counts,
            key=lambda pair: (-pair_counts[pair], pair)
        )

        merges.append(best_pair)

        merged_tokens = []
        i = 0

        while i < len(tokens):
            if (
                i < len(tokens) - 1
                and (tokens[i], tokens[i + 1]) == best_pair
            ):
                merged_tokens.append(tokens[i] + tokens[i + 1])
                i += 2
            else:
                merged_tokens.append(tokens[i])
                i += 1

        tokens = merged_tokens

    return merges


def encode(text: str, merges: list[tuple[str, str]]) -> list[str]:
    tokens = list(text)

    for left, right in merges:
        merged_tokens = []
        i = 0

        while i < len(tokens):
            if (
                i < len(tokens) - 1
                and tokens[i] == left
                and tokens[i + 1] == right
            ):
                merged_tokens.append(left + right)
                i += 2
            else:
                merged_tokens.append(tokens[i])
                i += 1

        tokens = merged_tokens

    return tokens


def decode(tokens: list[str]) -> str:
    return "".join(tokens)
