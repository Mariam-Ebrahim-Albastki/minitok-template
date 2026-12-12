
from pathlib import Path
import tiktoken

from minitok.spec import load_spec
from minitok.automata import build_token_dfa, scan
from minitok.bpe_from_scratch import train_bpe, encode, decode


# Load corpus and token specification
folder = Path(__file__).resolve().parent
corpus_path = folder / "corpus.txt"

text = corpus_path.read_text(encoding="utf-8")

spec = load_spec(str(folder / "tokens.json"))
dfa = build_token_dfa(spec)


# Part A tokenizer
our_tokens = list(scan(dfa, spec, text))


# OpenAI tokenizer
encoding = tiktoken.get_encoding("cl100k_base")
openai_tokens = encoding.encode(text)


print("=== Corpus Information ===")
print("Corpus size:", corpus_path.stat().st_size, "bytes")


print("\n=== Tokenizer Comparison ===")
print("Minitok token classes:", len(spec.tokens))
print("Minitok total tokens:", len(our_tokens))
print(
    "Minitok unique lexemes:",
    len(set(t.lexeme for t in our_tokens))
)
print("Tiktoken vocabulary size:", encoding.n_vocab)
print("Tiktoken total tokens:", len(openai_tokens))


# Compare individual samples
samples = [
    "antidisestablishmentarianism",
    "pneumonoultramicroscopicsilicovolcanoconiosis",
    "veryLongVariableNameForTokenizationExperiment",
    "123456789",
    "3.14159265",
    "\U0001F60A",
    "\U0001F680"
]


print("\n=== Sample Comparison ===")

for sample in samples:

    a_tokens = list(scan(dfa, spec, sample))
    b_tokens = encoding.encode(sample)

    print("\nSample (escaped):", ascii(sample))
    print("UTF-8 bytes:", sample.encode("utf-8").hex(" "))

    print("Minitok count:", len(a_tokens))
    print(
        "Minitok tokens:",
        [ascii(t.lexeme) for t in a_tokens]
    )

    print("Tiktoken count:", len(b_tokens))

    pieces = [
        encoding.decode_single_token_bytes(token)
        for token in b_tokens
    ]

    print(
        "Tiktoken pieces (hex bytes):",
        [piece.hex(" ") for piece in pieces]
    )


# Scratch BPE bonus experiment
print("\n=== Scratch BPE Experiment ===")

merges = train_bpe(text, 100)

scratch_tokens = encode(text, merges)

print("Number of merges:", len(merges))
print("First 10 merges:", merges[:10])

print("Scratch BPE total tokens:", len(scratch_tokens))
print("Tiktoken total tokens:", len(openai_tokens))

print(
    "Round-trip successful:",
    decode(scratch_tokens) == text
)


# Compare Scratch BPE and Tiktoken on samples
print("\n=== Scratch BPE Sample Comparison ===")

for sample in samples:

    scratch_sample_tokens = encode(sample, merges)

    tiktoken_sample_tokens = encoding.encode(sample)

    tiktoken_pieces = [
        encoding.decode_single_token_bytes(token)
        for token in tiktoken_sample_tokens
    ]

    print("\nSample (escaped):", ascii(sample))

    print(
        "Scratch BPE tokens:",
        [ascii(token) for token in scratch_sample_tokens]
    )

    print(
        "Tiktoken pieces (hex bytes):",
        [piece.hex(" ") for piece in tiktoken_pieces]
    )
