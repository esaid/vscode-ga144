# Pre-processor for GA144 Forth sources: merges the words of Libraries/*.ga
# into the user code (see CLAUDE.md "The library pre-processor").
#
# Rules
# - "require X" lines load Libraries/X.ga and are commented out in the output.
# - A library word alone on its line is APPENDED to the end of the file
#   (normal call).
# - A library word used inside a line is INLINED (its body replaces the word),
#   unless its body contains an early ";" (e.g. max, min, u*): then it is
#   appended and called, because inlining removes the ";".
# - Library words used by appended/inlined words are appended too (dependencies).
# Matching is done on whole words, outside comments ( \ ... and ( ... ) ), so
# a word is never found inside another word (pi / pin, * / */) or in a comment.
import os
import re


def read_file(File_input):
    with open(File_input, 'r') as f:
        return f.read()


def find_all_index_in_list(s, string_found):
    return [index for index in range(len(s)) if s.startswith(string_found, index)]


def strip_backslash_comments(text):
    """Remove \\ comments (to end of line), so text such as ': x' in a comment
    is not taken for a definition."""
    out = []
    for line in text.split('\n'):
        m = re.search(r'(?<!\S)\\(?!\S)', line)
        out.append(line[:m.start()] if m else line)
    return '\n'.join(out)


def creation_dictionnaire(code_bibliotheque_):
    code_bibliotheque_ = strip_backslash_comments(code_bibliotheque_)
    dict_code_bibliotheque = {}
    # a definition starts with ': ' in column 0 and ends at the last ';'
    # before the next definition (a nested or indented ': ' stays inside, and
    # early ';' exits are kept, also in the last definition of the file)
    starts = [m.start() for m in re.finditer(r'(?m)^: ', code_bibliotheque_)]
    for i, start in enumerate(starts):
        stop = starts[i + 1] if i + 1 < len(starts) else len(code_bibliotheque_)
        end = code_bibliotheque_.rfind(';', start, stop)
        if end < 0:
            continue
        code_bibli = code_bibliotheque_[start:end + 1]
        cle_code_bibliotheque = code_bibli.split()[1]
        # 'end' is the legacy sentinel definition (': end <lib> ;'), not a real word
        if cle_code_bibliotheque == 'end':
            continue
        dict_code_bibliotheque[cle_code_bibliotheque] = code_bibli.replace(': ', '')
    return dict_code_bibliotheque


def dictionnaire_bibliotheque_total(list_bibliotheque_, directoryBibliotheque_):
    dict_bibliotheque_ = {}
    for ll in list_bibliotheque_:
        dict_bibliotheque_.update(creation_dictionnaire(read_file(os.path.join(directoryBibliotheque_, ll))))
    return dict_bibliotheque_


def code_segments(line):
    """Split a line into (is_code, text) segments; comments are \\ to end of line
    and ( ... ) where ( is a word. Concatenating the texts gives the line back."""
    segments = []
    pos = 0
    for m in re.finditer(r'\S+', line):
        word = m.group()
        if word == '\\':
            segments.append((True, line[pos:m.start()]))
            segments.append((False, line[m.start():]))
            return segments
        if word == '(' and m.start() >= pos:
            end = line.find(')', m.end())
            end = len(line) if end < 0 else end + 1
            segments.append((True, line[pos:m.start()]))
            segments.append((False, line[m.start():end]))
            pos = end
    segments.append((True, line[pos:]))
    return segments


def code_tokens(text):
    """Words of the code, comments excluded."""
    tokens = []
    for line in text.splitlines():
        for is_code, part in code_segments(line):
            if is_code:
                tokens.extend(part.split())
    return tokens


def definition_body(key, value):
    """Text of a definition after its name, final ; included."""
    return value[len(key):] if value.startswith(key) else value


def has_early_exit(key, value):
    """True when the body contains a ; before the final one."""
    tokens = code_tokens(definition_body(key, value))
    return ';' in tokens[:-1] or any(t.startswith(';') and t != ';' for t in tokens)


def inline_text(key, value):
    """Body without its final ; (used when the word is inlined)."""
    body = definition_body(key, value).rstrip()
    return body[:-1] if body.endswith(';') else body


CARRY_MARK = '( carry )'


def is_carry_word(value):
    """Words marked ( carry ) need carry mode: compiled between +cy and -cy,
    they must be called (never inlined)."""
    return CARRY_MARK in value


def appended_text(key, value):
    """Definition appended to the output. A carry word becomes an entry word
    whose first instruction is a jump compiled under +cy (slot 0 jump with
    bit 9 set: switches the F18A to carry mode) to the real body; its final ;
    returns to the caller with the caller's P, so carry mode ends there."""
    if not is_carry_word(value):
        return ': ' + value + '\n'
    body = definition_body(key, value)
    return ': ' + key + ' ' + key + '.cy ;\n: ' + key + '.cy' + body + '\n'


def carry_block(texts):
    """All carry words in one +cy ... -cy block. ga-tools creates the first
    word after +cy before switching mode, so a padding word comes first."""
    if not texts:
        return ''
    return '+cy\n: cy.pad ;\n' + ''.join(texts) + '-cy\n'


def code_to_add_to_replace(list_code_, dict_bibliotheque_):
    """Returns (words to append in order, words to inline)."""
    to_add = []
    to_inline = set()
    for lc in list_code_:
        if lc in dict_bibliotheque_:
            if lc not in to_add:
                to_add.append(lc)
            continue
        for tok in code_tokens(lc):
            if tok in dict_bibliotheque_:
                to_inline.add(tok)
    # words with an early ; or needing carry mode cannot be inlined
    for key in sorted(to_inline):
        if has_early_exit(key, dict_bibliotheque_[key]) or is_carry_word(dict_bibliotheque_[key]):
            to_add.append(key)
    to_inline -= set(to_add)
    # dependencies: library words used inside appended or inlined words
    queue = list(to_add) + sorted(to_inline)
    while queue:
        key = queue.pop(0)
        for tok in code_tokens(definition_body(key, dict_bibliotheque_[key])):
            if tok in dict_bibliotheque_ and tok != key and tok not in to_add:
                to_add.append(tok)
                to_inline.discard(tok)
                queue.append(tok)
    return to_add, to_inline


def replace_words(line, mapping):
    """Replace whole words of the code part of a line (comments untouched)."""
    out = []
    for is_code, part in code_segments(line):
        if is_code:
            part = re.sub(r'(?<!\S)(\S+)(?!\S)',
                          lambda m: mapping.get(m.group(1), m.group(1)), part)
        out.append(part)
    return ''.join(out)


def extraction_code(code_):
    # liste_code , separation des lignes , suppression espaces
    return list(filter(lambda x: x != '', list(map(str.strip, code_.splitlines()))))


def creation_bibliotheque(list_code_, directoryBibliotheque_):
    # "require X" lines -> Libraries/X.ga
    list_bibliotheque = [l.split()[1] + '.ga' for l in list_code_
                         if l.split()[0] == 'require' and len(l.split()) > 1]
    return dictionnaire_bibliotheque_total(list_bibliotheque, directoryBibliotheque_)


def code_manipulation(list_code_, dict_bibliotheque_, code, file_ga_):
    to_add, to_inline = code_to_add_to_replace(list_code_, dict_bibliotheque_)
    mapping = {k: inline_text(k, dict_bibliotheque_[k]) for k in to_inline}
    lines = []
    for line in code.split('\n'):
        words = line.split()
        if words and words[0] == 'require':
            lines.append('\\ ' + line.lstrip())
        else:
            lines.append(replace_words(line, mapping) if mapping else line)
    out = '\n'.join(lines)
    carry = []
    for key in to_add:
        if is_carry_word(dict_bibliotheque_[key]):
            carry.append(appended_text(key, dict_bibliotheque_[key]))
        else:
            out += appended_text(key, dict_bibliotheque_[key])
    out += carry_block(carry)
    with open(file_ga_, 'w') as f:
        f.write(out)


def user_definitions(code):
    """Names defined in the user code (: name): they take priority over the library."""
    tokens = code_tokens(code)
    return {tokens[i + 1] for i, t in enumerate(tokens[:-1]) if t == ':'}


def generation_code(code, directoryBibliotheque, file_ga_):
    list_code = extraction_code(code)
    library = creation_bibliotheque(list_code, directoryBibliotheque)
    for name in user_definitions(code):
        library.pop(name, None)
    code_manipulation(list_code, library, code, file_ga_)
