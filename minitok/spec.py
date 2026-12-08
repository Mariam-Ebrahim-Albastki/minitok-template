r"""Part A1 — Token specification loader and validator.

A token specification is a JSON object:

{
  "tokens": [
    {"name": "WS",    "regex": "( |\t|\n)*",        "skip": true},
    {"name": "FLOAT", "regex": "<digit>*.<digit>*", "skip": false},
    {"name": "INT",   "regex": "<digit>*",          "skip": false},
    {"name": "IDENT", "regex": "<letter>(<letter>|<digit>|_)*", "skip": false},
    {"name": "OP",    "regex": "==|=|\+|-|\*|/|<|>", "skip": false}
  ]
}

Regex syntax (a small extension of Sipser §1.3):
  literals          letters, digits, and the operator characters + - * / < > =
                    when they are NOT acting as operators (use \\ to escape
                    operator chars: \\* means literal asterisk)
  <letter>          shorthand class: a-z A-Z
  <digit>           shorthand class: 0-9
  a|b               union
  ab                concatenation
  a*                Kleene star (in this spec: ONE or more repetitions, i.e.
                    the regular operation a(a)*  — "plus" — because a token
                    must be non-empty; see README §A2)
  ( ... )           grouping
  Precedence: * > concatenation > |

`skip: true` token classes (typically whitespace/comments) are recognized
and discarded by the scanner instead of being emitted.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class SpecError(ValueError):
    """Raised when a token specification is invalid."""


@dataclass
class TokenClass:
    name: str
    regex: str
    skip: bool = False


@dataclass
class TokenSpec:
    tokens: list[TokenClass] = field(default_factory=list)

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.tokens]


def load_spec(source: str | Path) -> TokenSpec:
    """Load and validate a token specification from a JSON file path or a
    JSON string.

    Must raise SpecError (with a helpful message) for:
      - malformed JSON
      - missing/empty "tokens" list
      - duplicate token names
      - empty regex strings
      - regexes that can match the empty string (tokens must be non-empty)
      - unknown shorthand classes or unbalanced parentheses

    Returns a TokenSpec preserving the declared order (order defines
    priority for maximal-munch tie-breaking: earlier = higher priority).
    """
   
    # Read the token information from a file or JSON text.
    if isinstance(source, Path):
        json_text = source.read_text(encoding="utf-8")
    elif isinstance(source, str) and source.lstrip().startswith(("{", "[")):
        json_text = source
    elif isinstance(source, str):
        json_text = Path(source).read_text(encoding="utf-8")
    else:
        raise SpecError("Please provide a JSON file or JSON text")

    try:
        token_info = json.loads(json_text)
    except json.JSONDecodeError as problem:
        raise SpecError(f"Invalid JSON format: {problem}") from problem

    if not isinstance(token_info, dict):
        raise SpecError("Token specification must be a JSON object")

    token_list = token_info.get("tokens")
    if not isinstance(token_list, list) or len(token_list) == 0:
        raise SpecError("The tokens list cannot be empty")

    def check_regex(pattern):
        position = 0

        def read_expression():
            nonlocal position
            read_sequence()

            while position < len(pattern) and pattern[position] == "|":
                position += 1
                read_sequence()

        def read_sequence():
            nonlocal position
            found = False

            while position < len(pattern) and pattern[position] not in "|)":
                read_atom()
                found = True

                if position < len(pattern) and pattern[position] == "*":
                    position += 1

                    if position < len(pattern) and pattern[position] == "*":
                        raise SpecError("Repeated * in regex")

            if not found:
                raise SpecError("Empty expression in regex")

        def read_atom():
            nonlocal position
            character = pattern[position]

            if character == "(":
                position += 1
                read_expression()

                if position >= len(pattern) or pattern[position] != ")":
                    raise SpecError("Unbalanced parentheses")

                position += 1
                return

            if character == "\\":
                position += 1

                if position >= len(pattern):
                    raise SpecError("Invalid escape in regex")

                position += 1
                return

            if character == "*":
                raise SpecError("Unexpected * in regex")

            if pattern.startswith("<letter>", position):
                position += len("<letter>")
                return

            if pattern.startswith("<digit>", position):
                position += len("<digit>")
                return

            if character == "<":
                end = pattern.find(">", position + 1)

                if end != -1:
                    class_name = pattern[position + 1:end]

                    if class_name.isalpha():
                        raise SpecError(
                            f"Unknown shorthand: <{class_name}>"
                        )

            position += 1

        read_expression()

        if position != len(pattern):
            raise SpecError("Invalid regex syntax")

    checked_tokens = []
    used_names = set()

    for item in token_list:
        if not isinstance(item, dict):
            raise SpecError("Each token must be an object")

        token_name = item.get("name")
        token_regex = item.get("regex")
        skip_value = item.get("skip", False)

        if not isinstance(token_name, str) or not token_name.strip():
            raise SpecError("Invalid token name")

        if token_name in used_names:
            raise SpecError(f"Duplicate token name: {token_name}")

        if not isinstance(token_regex, str) or not token_regex:
            raise SpecError(f"Invalid regex for {token_name}")

        if not isinstance(skip_value, bool):
            raise SpecError(f"Invalid skip value for {token_name}")

        check_regex(token_regex)

        used_names.add(token_name)

        checked_tokens.append(
            TokenClass(
                name=token_name,
                regex=token_regex,
                skip=skip_value
            )
        )

    return TokenSpec(tokens=checked_tokens)

