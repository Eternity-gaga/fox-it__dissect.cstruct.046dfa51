from __future__ import annotations

import string
from typing import TYPE_CHECKING, Callable

from dissect.cstruct.exceptions import ExpressionParserError, ExpressionTokenizerError

if TYPE_CHECKING:
    from dissect.cstruct import cstruct


HEXBIN_SUFFIX = {"x", "X", "b", "B"}


class ExpressionTokenizer:
    def __init__(self, expression: str):
        """Initialize the tokenizer with the expression to parse."""
        self.expression = expression
        self.pos = 0
        self.current_token = None
        self.tokens = []

    def equal(self, token: str, expected: (str | set[str])) -> bool:
        """Check if token matches expected value or is in expected set."""
        if isinstance(expected, str):
            return token == expected
        return token in expected

    def alnum(self, token: str) -> bool:
        """Check if token is alphanumeric."""
        return token.isalnum() or token == '_'

    def alpha(self, token: str) -> bool:
        """Check if token is alphabetic."""
        return token.isalpha() or token == '_'

    def digit(self, token: str) -> bool:
        """Check if token is a digit."""
        return token.isdigit()

    def hexdigit(self, token: str) -> bool:
        """Check if token is a hexadecimal digit."""
        return token.lower() in '0123456789abcdef'

    def operator(self, token: str) -> bool:
        """Check if token is an operator."""
        return token in {'|', '^', '&', '<<', '>>', '+', '-', '*', '/', '%', '~', '(', ')'}

    def match(self, func: (Callable[[str], bool] | None) = None, expected: (
            str | None) = None, consume: bool = True, append: bool = True) -> bool:
        """Check if current token matches criteria and optionally consume it."""
        if self.eol():
            return False

        token = self.expression[self.pos]
        matched = False

        if func is not None:
            matched = func(token)
        elif expected is not None:
            matched = self.equal(token, expected)

        if matched and consume:
            self.consume()
            if append:
                self.tokens.append(token)

        return matched

    def consume(self) -> None:
        """Advance to the next character in the expression."""
        if not self.eol():
            self.pos += 1

    def eol(self) -> bool:
        """Check if we've reached the end of the expression."""
        return self.pos >= len(self.expression)

    def get_token(self) -> str:
        """Get the current token without consuming it."""
        if self.eol():
            return ''
        return self.expression[self.pos]

    def tokenize(self) -> list[str]:
        """Tokenize the expression into a list of tokens."""
        while not self.eol():
            current = self.get_token()

            # Skip whitespace
            if current.isspace():
                self.consume()
                continue

            # Handle numbers (decimal, hex, binary)
            if self.digit(current):
                num = []
                while not self.eol() and (self.digit(current) or current.lower() in HEXBIN_SUFFIX or current in {'x', 'X', 'b', 'B', 'o', 'O'}):
                    num.append(current)
                    self.consume()
                    if not self.eol():
                        current = self.get_token()
                    else:
                        break
                self.tokens.append(''.join(num))
                continue

            # Handle operators
            if self.operator(current):
                # Handle multi-character operators (<< and >>)
                if current in {'<', '>'}:
                    next_pos = self.pos + 1
                    if next_pos < len(self.expression) and self.expression[next_pos] == current:
                        self.tokens.append(current * 2)
                        self.consume()
                        self.consume()
                        continue
                self.tokens.append(current)
                self.consume()
                continue

            # Handle identifiers
            if self.alpha(current):
                ident = []
                while not self.eol() and self.alnum(current):
                    ident.append(current)
                    self.consume()
                    if not self.eol():
                        current = self.get_token()
                    else:
                        break
                self.tokens.append(''.join(ident))
                continue

            # Handle anything else as a single character token
            self.tokens.append(current)
            self.consume()

        return self.tokens


class Expression:
    """Expression parser for calculations in definitions."""

    binary_operators = {
        "|": lambda a, b: a | b,
        "^": lambda a, b: a ^ b,
        "&": lambda a, b: a & b,
        "<<": lambda a, b: a << b,
        ">>": lambda a, b: a >> b,
        "+": lambda a, b: a + b,
        "-": lambda a, b: a - b,
        "*": lambda a, b: a * b,
        "/": lambda a, b: a // b,
        "%": lambda a, b: a % b,
    }

    unary_operators = {
        "u": lambda a: -a,
        "~": lambda a: ~a,
    }

    precedence_levels = {
        "|": 0,
        "^": 1,
        "&": 2,
        "<<": 3,
        ">>": 3,
        "+": 4,
        "-": 4,
        "*": 5,
        "/": 5,
        "%": 5,
        "u": 6,
        "~": 6,
        "sizeof": 6,
    }

    def __init__(self, cstruct: cstruct, expression: str):
        self.cstruct = cstruct
        self.expression = expression
        self.tokens = ExpressionTokenizer(expression).tokenize()
        self.stack = []
        self.queue = []

    def __repr__(self) -> str:
        return self.expression

    def precedence(self, o1: str, o2: str) -> bool:
        return self.precedence_levels[o1] >= self.precedence_levels[o2]

    def evaluate_exp(self) -> None:
        operator = self.stack.pop(-1)
        res = 0

        if len(self.queue) < 1:
            raise ExpressionParserError("Invalid expression: not enough operands")

        right = self.queue.pop(-1)
        if operator in self.unary_operators:
            res = self.unary_operators[operator](right)
        else:
            if len(self.queue) < 1:
                raise ExpressionParserError("Invalid expression: not enough operands")

            left = self.queue.pop(-1)
            res = self.binary_operators[operator](left, right)

        self.queue.append(res)

    def is_number(self, token: str) -> bool:
        return token.isnumeric() or (len(token) > 2 and token[0] == "0" and token[1] in ("x", "X", "b", "B", "o", "O"))

    def evaluate(self, context: dict[str, int] | None = None) -> int:
        """Evaluates an expression using a Shunting-Yard implementation."""

        self.stack = []
        self.queue = []
        operators = set(self.binary_operators.keys()) | set(self.unary_operators.keys())

        context = context or {}
        tmp_expression = self.tokens

        # Unary minus tokens; we change the semantic of '-' depending on the previous token
        for i in range(len(self.tokens)):
            if self.tokens[i] == "-":
                if i == 0:
                    self.tokens[i] = "u"
                    continue
                if self.tokens[i - 1] in operators or self.tokens[i - 1] == "u" or self.tokens[i - 1] == "(":
                    self.tokens[i] = "u"
                    continue

        i = 0
        while i < len(tmp_expression):
            current_token = tmp_expression[i]
            if self.is_number(current_token):
                self.queue.append(int(current_token, 0))
            elif current_token in context:
                self.queue.append(int(context[current_token]))
            elif current_token in self.cstruct.consts:
                self.queue.append(int(self.cstruct.consts[current_token]))
            elif current_token in self.unary_operators:
                self.stack.append(current_token)
            elif current_token == "sizeof":
                if len(tmp_expression) < i + 3 or (tmp_expression[i + 1] != "(" or tmp_expression[i + 3] != ")"):
                    raise ExpressionParserError("Invalid sizeof operation")
                self.queue.append(len(self.cstruct.resolve(tmp_expression[i + 2])))
                i += 3
            elif current_token in operators:
                while (
                    len(self.stack) != 0 and self.stack[-1] != "(" and (self.precedence(self.stack[-1], current_token))
                ):
                    self.evaluate_exp()
                self.stack.append(current_token)
            elif current_token == "(":
                if i > 0:
                    previous_token = tmp_expression[i - 1]
                    if self.is_number(previous_token):
                        raise ExpressionParserError(
                            f"Parser expected sizeof or an arethmethic operator instead got: '{previous_token}'"
                        )

                self.stack.append(current_token)
            elif current_token == ")":
                if i > 0:
                    previous_token = tmp_expression[i - 1]
                    if previous_token == "(":
                        raise ExpressionParserError(
                            f"Parser expected an expression, instead received empty parenthesis. Index: {i}"
                        )

                if len(self.stack) == 0:
                    raise ExpressionParserError("Invalid expression")

                while self.stack[-1] != "(":
                    self.evaluate_exp()

                self.stack.pop(-1)
            else:
                raise ExpressionParserError(f"Unmatched token: '{current_token}'")
            i += 1

        while len(self.stack) != 0:
            if self.stack[-1] == "(":
                raise ExpressionParserError("Invalid expression")

            self.evaluate_exp()

        if len(self.queue) != 1:
            raise ExpressionParserError("Invalid expression")

        return self.queue[0]
