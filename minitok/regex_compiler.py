
from __future__ import annotations

from dataclasses import dataclass

from .automata import EPS, NFA


class RegexSyntaxError(ValueError):
    """Raised for malformed regular expressions."""


@dataclass
class _Node:
    kind: str
    value: str = ""
    children: list["_Node"] | None = None


class _Parser:
    def __init__(self, regex: str):
        self.regex = regex
        self.pos = 0

    def parse(self) -> _Node:
        if not self.regex:
            raise RegexSyntaxError("Empty regular expression")

        node = self.parse_union()

        if self.pos != len(self.regex):
            raise RegexSyntaxError("Unexpected character")

        return node

    def parse_union(self) -> _Node:
        children = [self.parse_concat()]

        while self.pos < len(self.regex) and self.regex[self.pos] == "|":
            self.pos += 1
            if self.pos >= len(self.regex) or self.regex[self.pos] in "|)":
                raise RegexSyntaxError("Missing expression after |")
            children.append(self.parse_concat())

        if len(children) == 1:
            return children[0]

        return _Node("union", children=children)

    def parse_concat(self) -> _Node:
        children = []

        while self.pos < len(self.regex) and self.regex[self.pos] not in "|)":
            children.append(self.parse_star())

        if not children:
            raise RegexSyntaxError("Empty expression")

        if len(children) == 1:
            return children[0]

        return _Node("concat", children=children)

    def parse_star(self) -> _Node:
        node = self.parse_atom()

        while self.pos < len(self.regex) and self.regex[self.pos] == "*":
            self.pos += 1
            node = _Node("plus", children=[node])

        return node

    def parse_atom(self) -> _Node:
        if self.pos >= len(self.regex):
            raise RegexSyntaxError("Missing expression")

        char = self.regex[self.pos]

        if char == "(":
            self.pos += 1
            node = self.parse_union()

            if self.pos >= len(self.regex) or self.regex[self.pos] != ")":
                raise RegexSyntaxError("Unbalanced opening parenthesis")

            self.pos += 1
            return node

        if char == ")":
            raise RegexSyntaxError("Unexpected closing parenthesis")

        if char in "|*":
            raise RegexSyntaxError("Unexpected operator")

        if char == "\\":
            self.pos += 1
            if self.pos >= len(self.regex):
                raise RegexSyntaxError("Dangling escape")

            literal = self.regex[self.pos]
            self.pos += 1
            return _Node("literal", value=literal)

        if char == "<":
            end = self.regex.find(">", self.pos + 1)

            if end != -1:
                name = self.regex[self.pos + 1:end]

                if name and name.isalpha():
                    if name not in ("letter", "digit"):
                        raise RegexSyntaxError(
                            f"Unknown character class: {name}"
                        )

                    self.pos = end + 1
                    return _Node("class", value=name)

            self.pos += 1
            return _Node("literal", value="<")

        self.pos += 1
        return _Node("literal", value=char)


def parse(regex: str) -> _Node:
    return _Parser(regex).parse()


def compile_regex(regex: str) -> NFA:
    root = parse(regex)

    states = set()
    alphabet = set()
    transitions = {}
    next_state = 0

    def new_state():
        nonlocal next_state
        state = next_state
        next_state += 1
        states.add(state)
        transitions[state] = {}
        return state

    def add_transition(source, symbol, target):
        transitions[source].setdefault(symbol, set()).add(target)

        if symbol != EPS:
            alphabet.add(symbol)

    def compile_node(node):
        start = new_state()
        accept = new_state()

        if node.kind == "literal":
            add_transition(start, node.value, accept)

        elif node.kind == "class":
            characters = (
                "abcdefghijklmnopqrstuvwxyz"
                "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                if node.value == "letter"
                else "0123456789"
            )

            for char in characters:
                add_transition(start, char, accept)

        elif node.kind == "concat":
            fragments = [compile_node(child) for child in node.children]

            for i in range(len(fragments) - 1):
                add_transition(fragments[i][1], EPS, fragments[i + 1][0])

            add_transition(start, EPS, fragments[0][0])
            add_transition(fragments[-1][1], EPS, accept)

        elif node.kind == "union":
            for child in node.children:
                child_start, child_accept = compile_node(child)
                add_transition(start, EPS, child_start)
                add_transition(child_accept, EPS, accept)

        elif node.kind == "plus":
            child_start, child_accept = compile_node(node.children[0])

            add_transition(start, EPS, child_start)
            add_transition(child_accept, EPS, child_start)
            add_transition(child_accept, EPS, accept)

        return start, accept

    start, accept = compile_node(root)

    return NFA(
        states=states,
        alphabet=alphabet,
        transitions=transitions,
        start=start,
        accepts={accept},
    )
