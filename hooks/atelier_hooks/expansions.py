import re

SUBSTITUTION_WORD = "${substitution}"
REDIRECTION_WORD = "\0"
LITERAL_BRACE = "\1"

REDIRECTION = r"(?:(?<![^\s;|&()])\d+)?(?:&>>?|[<>]&|<<<|<<-?|>>|>\||<>|[<>])(?!\()"
BACKTICKS = r"`(?:\\.|[^`\\])*`"
QUOTED_PIECE = re.compile(r"\\.|\$\(|" + BACKTICKS + "|.", re.DOTALL)
COMMENT = r"(?<![^\s;|&(])(?<!\\\s)#[^\n]*"
PARAMETER = r"\$\{[^{}\"'`$\\\n]*\}"
PLAIN_PIECE = re.compile(
    "|".join([r"\\.", "'[^']*'", r"\$\(", BACKTICKS, PARAMETER, COMMENT, REDIRECTION, "."]), re.DOTALL
)


def _piece(code, index, quoted):
    return (QUOTED_PIECE if quoted else PLAIN_PIECE).match(code, index).group()


def _substitution_end(code, index):
    depth, quoted = 1, False
    while depth:
        if index >= len(code):
            raise ValueError("unclosed substitution")
        piece = _piece(code, index, quoted)
        index += len(piece)
        if piece == "$(":
            index = _substitution_end(code, index)
        elif piece == '"':
            quoted = not quoted
        elif not quoted and piece in ("(", ")"):
            depth += 1 if piece == "(" else -1
    return index


def _is_literal(piece, quoted):
    return quoted or piece[0] in "\\'" or piece.startswith("${")


def with_literal_braces(word):
    return word.replace(LITERAL_BRACE, "{")


def _is_redirection(piece, quoted):
    return not quoted and re.fullmatch(REDIRECTION, piece) is not None


def _is_comment(piece, quoted):
    return not quoted and len(piece) > 1 and piece[0] == "#"


def lift_expansions(code, is_text=False):
    """Returns the code with one word for each substitution and each redirection operator, and the substituted code.

    Without this, their parentheses and operators would split one command into several.
    A brace that the shell does not expand comes out as LITERAL_BRACE.
    Raises ValueError when a substitution is not closed.
    """
    kept, substituted, index, quoted = [], [], 0, is_text
    while index < len(code):
        piece = _piece(code, index, quoted)
        start, index = index, index + len(piece)
        if piece == "$(":
            index = _substitution_end(code, index)
            substituted.append(code[start + 2 : index - 1])
            piece = SUBSTITUTION_WORD
        elif len(piece) > 1 and piece[0] == "`":
            substituted.append(piece[1:-1])
            piece = SUBSTITUTION_WORD
        elif piece == '"':
            quoted = is_text or not quoted
        elif _is_comment(piece, quoted):
            piece = ""
        elif _is_redirection(piece, quoted):
            piece = " {} ".format(REDIRECTION_WORD)
        elif _is_literal(piece, quoted):
            piece = piece.replace("{", LITERAL_BRACE)
        kept.append(piece)
    return "".join(kept), substituted


def substitutions_in_text(text):
    """The code that the shell runs in text where quotes mean nothing, such as a heredoc body."""
    return lift_expansions(text, is_text=True)[1]


def without_redirections(words):
    targets = {index + 1 for index, word in enumerate(words) if word == REDIRECTION_WORD}
    return [word for index, word in enumerate(words) if word != REDIRECTION_WORD and index not in targets]
