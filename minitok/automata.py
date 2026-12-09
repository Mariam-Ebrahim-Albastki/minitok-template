"""Parts A3/A4 — Finite automata models, determinization, and the scanner.

Data model (plain Python, no external deps):

  - An NFA is a set of states with transitions
        nfa.transitions[state][symbol] -> set of states
    symbol is a single character, or EPS (epsilon).
  - A DFA has a total transition function
        dfa.transitions[state][symbol] -> state
  - Accepting states of a tokenizer DFA are *labeled* with the token-class
    name they recognize (dfa.accepts[state] == "IDENT"), because one DFA
    serves the whole token specification.

The scanner performs MAXIMAL MUNCH (longest match wins) with PRIORITY
tie-breaking: among equally-long matches at the same position, the token
class declared earliest in the spec wins.
"""

from __future__ import annotations

from dataclasses import dataclass, field

EPS = ""  # epsilon-transition marker


class ScanError(ValueError):
    """Raised when no token class matches at the current input position.

    `position` is the 0-based character offset of the failure."""

    def __init__(self, message: str, position: int):
        super().__init__(message)
        self.position = position


@dataclass
class NFA:
    states: set[int] = field(default_factory=set)
    alphabet: set[str] = field(default_factory=set)  # excludes EPS
    transitions: dict[int, dict[str, set[int]]] = field(default_factory=dict)
    start: int = 0
    accepts: set[int] = field(default_factory=set)

    def simulate(self, s: str) -> bool:
        current = eps_closure(self, {self.start})

        for char in s:
            next_states = set()

            for state in current:
                next_states.update(
                    self.transitions.get(state, {}).get(char, set())
                )

            current = eps_closure(self, next_states)

            if not current:
                return False

        return bool(current & self.accepts)


@dataclass
class DFA:
    states: set[int] = field(default_factory=set)
    alphabet: set[str] = field(default_factory=set)
    transitions: dict[int, dict[str, int]] = field(default_factory=dict)
    start: int = 0
    # tokenizer DFAs label accepting states with token-class names:
    accepts: dict[int, str] = field(default_factory=dict)

    def simulate(self, s: str) -> str | None:
        current = self.start

        for char in s:
            current = self.transitions.get(current, {}).get(char)

            if current is None:
                return None

        return self.accepts.get(current)


@dataclass
class Token:
    type: str
    lexeme: str
    position: int  # 0-based offset of the first character of the lexeme


def eps_closure(nfa: NFA, states: set[int]) -> set[int]:
    closure = set(states)
    stack = list(states)

    while stack:
        state = stack.pop()

        for target in nfa.transitions.get(state, {}).get(EPS, set()):
            if target not in closure:
                closure.add(target)
                stack.append(target)

    return closure



def determinize(nfa: NFA, label_of: dict[int, str], priority: list[str]) -> DFA:
    priority_order = {
        name: index for index, name in enumerate(priority)
    }

    start_set = frozenset(eps_closure(nfa, {nfa.start}))

    state_ids = {start_set: 0}
    unprocessed = [start_set]

    dfa = DFA(
        states={0},
        alphabet=set(nfa.alphabet),
        transitions={},
        start=0,
        accepts={}
    )

    dead_state_used = False

    while unprocessed:
        current_set = unprocessed.pop(0)
        current_id = state_ids[current_set]

        dfa.transitions[current_id] = {}

        matching_labels = [
            label_of[state]
            for state in current_set
            if state in label_of
        ]

        if matching_labels:
            dfa.accepts[current_id] = min(
                matching_labels,
                key=lambda name: priority_order.get(name, float("inf"))
            )

        for symbol in sorted(nfa.alphabet):
            next_states = set()

            for state in current_set:
                next_states.update(
                    nfa.transitions.get(state, {}).get(symbol, set())
                )

            next_set = frozenset(eps_closure(nfa, next_states))

            if not next_set:
                dfa.transitions[current_id][symbol] = -1
                dead_state_used = True
                continue

            if next_set not in state_ids:
                new_id = len(state_ids)
                state_ids[next_set] = new_id
                dfa.states.add(new_id)
                unprocessed.append(next_set)

            dfa.transitions[current_id][symbol] = state_ids[next_set]

    if dead_state_used:
        dfa.states.add(-1)
        dfa.transitions[-1] = {
            symbol: -1 for symbol in nfa.alphabet
        }

    return dfa




def build_token_dfa(spec: "TokenSpec") -> DFA:
    from .regex_compiler import compile_regex

    combined = NFA(
        states={0},
        alphabet=set(),
        transitions={0: {EPS: set()}},
        start=0,
        accepts=set()
    )

    label_of = {}
    next_state_id = 1

    for token in spec.tokens:
        token_nfa = compile_regex(token.regex)

        all_states = set(token_nfa.states)
        all_states.add(token_nfa.start)
        all_states.update(token_nfa.accepts)

        for source, paths in token_nfa.transitions.items():
            all_states.add(source)
            for targets in paths.values():
                all_states.update(targets)

        mapping = {
            old_state: next_state_id + index
            for index, old_state in enumerate(sorted(all_states))
        }

        next_state_id += len(mapping)

        combined.states.update(mapping.values())

        combined.transitions[0][EPS].add(
            mapping[token_nfa.start]
        )

        combined.alphabet.update(token_nfa.alphabet)

        for source, paths in token_nfa.transitions.items():
            new_source = mapping[source]

            combined.transitions.setdefault(new_source, {})

            for symbol, targets in paths.items():
                new_targets = {
                    mapping[target] for target in targets
                }

                combined.transitions[new_source].setdefault(
                    symbol, set()
                ).update(new_targets)

                if symbol != EPS:
                    combined.alphabet.add(symbol)

        for accept_state in token_nfa.accepts:
            new_accept = mapping[accept_state]

            combined.accepts.add(new_accept)
            label_of[new_accept] = token.name

    return determinize(
        combined,
        label_of,
        spec.names
    )




def scan(dfa: DFA, spec: "TokenSpec", text: str) -> list[Token]:
    found_tokens = []
    start_pos = 0

    skip_names = {item.name for item in spec.tokens if item.skip}

    while start_pos < len(text):
        current_state = dfa.start
        cursor = start_pos

        best_name = dfa.accepts.get(current_state)
        best_end = start_pos if best_name is not None else -1

        while cursor < len(text):
            letter = text[cursor]
            next_state = dfa.transitions.get(current_state, {}).get(letter)

            if next_state is None or next_state == -1:
                break

            current_state = next_state
            cursor += 1

            if current_state in dfa.accepts:
                best_name = dfa.accepts[current_state]
                best_end = cursor

        if best_end <= start_pos:
            raise ScanError(
                f"Cannot recognize token at position {start_pos}",
                start_pos
            )

        if best_name not in skip_names:
            found_tokens.append(
                Token(
                    type=best_name,
                    lexeme=text[start_pos:best_end],
                    position=start_pos
                )
            )

        start_pos = best_end

    return found_tokens

