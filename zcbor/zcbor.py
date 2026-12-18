#!/usr/bin/env python3
#
# Copyright (c) 2020 Nordic Semiconductor ASA
#
# SPDX-License-Identifier: Apache-2.0
#

from regex import compile, S, M, DOTALL
from pprint import pformat, pprint
from os import path, linesep, makedirs
from collections import defaultdict, namedtuple
from collections.abc import Hashable, Mapping
from typing import NamedTuple
from enum import Enum
from argparse import ArgumentParser, ArgumentTypeError, RawDescriptionHelpFormatter
from datetime import datetime
from itertools import tee, chain
from cbor2 import (
    loads,
    CBORTag,
    CBORDecoder,
    CBORDecodeError,
    CBORDecodeEOF,
    CBORSimpleValue,
    undefined,
)
import cbor2
import builtins

if hasattr(cbor2, "frozendict"):
    from cbor2 import frozendict as zfrozendict
elif hasattr(cbor2, "FrozenDict"):
    from cbor2 import FrozenDict as zfrozendict
elif hasattr(builtins, "frozendict"):
    from builtins import frozendict as zfrozendict
else:
    assert False, "Couldn't find a frozendict implementation."

from yaml import safe_load as yaml_load, dump as yaml_dump, YAMLError
from json import loads as json_load, dumps as json_dump
from io import BytesIO
from subprocess import Popen, PIPE
from pathlib import Path, PurePosixPath
from shutil import copyfile
import sys
from textwrap import wrap, indent
from codecs import decode as codec_decode
import warnings
from math import prod
import struct

regex_cache = {}
indentation = "\t"
newl_ind = "\n" + indentation

SCRIPT_PATH = Path(__file__).absolute().parent
PACKAGE_PATH = Path(__file__).absolute().parents[1]
PRELUDE_PATH = SCRIPT_PATH / "prelude.cddl"
VERSION_PATH = SCRIPT_PATH / "VERSION"
C_SRC_PATH = PACKAGE_PATH / "src"
C_INCLUDE_PATH = PACKAGE_PATH / "include"

__version__ = VERSION_PATH.read_text(encoding="utf-8").strip()

UINT8_MAX = 0xFF
UINT16_MAX = 0xFFFF
UINT32_MAX = 0xFFFFFFFF
UINT64_MAX = 0xFFFFFFFFFFFFFFFF

INT8_MAX = 0x7F
INT16_MAX = 0x7FFF
INT32_MAX = 0x7FFFFFFF
INT64_MAX = 0x7FFFFFFFFFFFFFFF

INT8_MIN = -0x80
INT16_MIN = -0x8000
INT32_MIN = -0x80000000
INT64_MIN = -0x8000000000000000

defaults = {
    "default_max_qty": 3,
    "default_max_qty_validate": 0xFFFF_FFFF,
    "print_time": False,
    "default_bit_size": 32,
}

UINT_MAX = {8: UINT8_MAX, 16: UINT16_MAX, 32: UINT32_MAX, 64: UINT64_MAX}
INT_MIN = {8: INT8_MIN, 16: INT16_MIN, 32: INT32_MIN, 64: INT64_MIN}
INT_MAX = {8: INT8_MAX, 16: INT16_MAX, 32: INT32_MAX, 64: INT64_MAX}

# A value bound, e.g. Bound(">=", 0).
Bound = namedtuple("Bound", ["op", "value"])
# The lower and upper Bound, either of them None if there is none.
Bounds = namedtuple("Bounds", ["lower", "upper"])


# These classes allow YAML files to specify float16/float32 precision using
# zcbor_float16 and zcbor_float32 tags, overriding cbor2's default float64.
class FloatBits:
    """Base class for custom float precision wrappers."""

    def __init__(self, value):
        """Generate bytes for CBOR encoding, and store the value they encode, i.e. rounded to the
        precision. ValueError if it isn't a float that fits the precision."""
        if isinstance(value, bool):
            raise ValueError(f"Invalid {self.__class__.__name__} value {value!r}: not a number")
        try:
            packed = struct.pack(self.pattern, float(value))
        except (TypeError, ValueError, OverflowError) as e:
            raise ValueError(f"Invalid {self.__class__.__name__} value {value!r}: {e}") from e
        self.bytes = self.prefix + packed
        self._value = struct.unpack(self.pattern, packed)[0]

    def __repr__(self):
        return f"{self.__class__.__name__}({self._value})"

    # Compare and hash by value, like the floats that cbor2 decodes CBOR floats to: a wrapper is
    # equal to a float, int or other wrapper with the same value, since the precision is only a
    # matter of encoding. NaN is unequal to everything, like a float NaN.
    @staticmethod
    def _val(other):
        return other._value if isinstance(other, FloatBits) else other

    def __eq__(self, other):
        return self._value == self._val(other)

    def __lt__(self, other):
        return self._value < self._val(other)

    def __le__(self, other):
        return self._value <= self._val(other)

    def __gt__(self, other):
        return self._value > self._val(other)

    def __ge__(self, other):
        return self._value >= self._val(other)

    def __hash__(self):
        return hash(self._value)


class Float16(FloatBits):
    """Wrapper for float16 (half precision) CBOR encoding (0xf9 + 2 bytes)"""

    pattern = ">e"
    prefix = b"\xf9"


class Float32(FloatBits):
    """Wrapper for float32 (single precision) CBOR encoding (0xfa + 4 bytes)"""

    pattern = ">f"
    prefix = b"\xfa"


class Float64(FloatBits):
    """Wrapper for float64 (double precision) CBOR encoding (0xfb + 8 bytes)"""

    pattern = ">d"
    prefix = b"\xfb"


# The FloatBits class of each CBOR float size (in bytes).
float_bits_classes = {2: Float16, 4: Float32, 8: Float64}


def _custom_float_encoder(encoder, value):
    """
    Custom CBOR encoder for Float16/Float32/Float64 wrappers.

    Without this, cbor2.dumps() auto-optimizes floats (e.g., 0.5 becomes float16).
    This encoder intercepts Float16/Float32/Float64 objects and encodes them
    with the correct CBOR type markers (0xf9/0xfa/0xfb).
    """
    if isinstance(value, FloatBits):
        encoder.write(value.bytes)
    else:
        raise TypeError(f"Cannot encode type {type(value)}: {value}")


def _dumps(obj, canonical=False):
    """cbor2.dumps() that can encode the Float16/Float32/Float64 wrappers. Use it for all encoding,
    since any object converted from YAML/JSON can contain wrappers."""
    return cbor2.dumps(obj, canonical=canonical, default=_custom_float_encoder)


# ============================================================================


class CddlWarning(UserWarning):
    """Warning about CDDL that zcbor doesn't fully support, or that is likely a mistake."""


class CddlParsingError(Exception):
    def zcbor_add_note(self, note):
        """Add a note, unless it repeats the last one (e.g. the same CDDL string twice).

        An earlier repeat that is not the last note is kept: it is another level, e.g. in a cycle.
        """
        if hasattr(self, "add_note"):
            if getattr(self, "__notes__", [])[-1:] == [note]:
                return
            self.add_note(note)
        else:
            # Workaround for Python versions before 3.11 where exceptions don't have add_note().
            if not hasattr(self, "zcbor_notes"):
                self.zcbor_notes = []
            if self.zcbor_notes[-1:] != [note]:
                self.zcbor_notes.append(note)


class _ParseState(Enum):
    """Marker for a type in my_types or my_control_groups that is being parsed.

    Must not be a StrEnum or str subclass, since parse_type() treats str values as unparsed CDDL.
    """

    BEING_PARSED = "being parsed"


def getrp(pattern, flags=0, dotall=True):
    """Get a compiled regex pattern from the cache. Add it to the cache if not present."""
    if dotall:
        flags |= DOTALL
    pattern_key = pattern if not flags else (pattern, flags)
    if pattern_key not in regex_cache:
        regex_cache[pattern_key] = compile(pattern, flags)
    return regex_cache[pattern_key]


rquotes = r"{startend}(?P<item>(\\{startend}|[^{startend}])*?)(?<!\\){startend}"  # Regex for string enclosed by quotes (start and end are the same)
rparens = r"(?P<{name}>{start}(?P<item>(?>[^{start}{end}]+|(?&{name}))*){end})"  # Regex for string enclosed by parens/brackets (start and end are different)

rquote = rquotes.format(startend=r"\'")
rdquote = rquotes.format(startend=r"\"")
rparen = rparens.format(name="paren", start=r"\(", end=r"\)")
rbracket = rparens.format(name="bracket", start=r"\[", end=r"\]")
rcurly = rparens.format(name="curly", start=r"{", end=r"}")
rcomment = r";(([^\n]*))"  # Regex for comment starting with ';' and ending with newline or end of string


def delimited(delimiter, named=None, only_quotes=False):
    """Regex for delimited item, which ignores delimiters inside parens/quotes.

    Matches everything up to the first instance of the delimiter that is not inside parens
    or quotes. `named` must be eiter "inside", "outside", or None.
    If `named` is "inside", the item will be in a group named 'item', excluding the delimiter.
    If `named` is "outside", the item will be in a group named 'item', including the delimiter.
    """
    name = rf"(?P<item>" if named == "inside" else rf"?P<item>(" if named == "outside" else "("
    e = rf"{rquote}|{rdquote}" if only_quotes else rf"{rquote}|{rdquote}|{rparen}|{rbracket}|{rcurly}"
    s = "\"'" if only_quotes else r"""\(\)\[\]{{}}"'"""
    enclosed = e.replace(r"?P<item>", "")
    return rf"""({name}(({enclosed})|[^{s}])+?){delimiter})"""


def sizeof(num):
    """Size of "additional" field if num is encoded as int"""
    if num <= 23:
        return 0
    elif num <= UINT8_MAX:
        return 1
    elif num <= UINT16_MAX:
        return 2
    elif num <= UINT32_MAX:
        return 4
    elif num <= UINT64_MAX:
        return 8
    else:
        raise ValueError("Number too large (more than 64 bits).")


def check_cbor_int(value, what="Integer"):
    """Raise an error if value is outside the range of CBOR integers."""
    if not -(2**64) <= value <= UINT64_MAX:
        raise CddlParsingError(
            f"{what} {value} is outside the range of CBOR integers (-2^64 to 2^64-1)."
        )


def verbose_print(verbose_flag, *things):
    """Print only if verbose"""
    if verbose_flag:
        print(*things)


def verbose_pprint(verbose_flag, *things):
    """Pretty print only if verbose"""
    if verbose_flag:
        pprint(*things)


def print_unless_quiet(quiet_flag, *things):
    """Print only if not quiet"""
    if not quiet_flag:
        print(*things)


global_counter = 0


def counter(reset=False):
    """Retrieve a unique id."""
    global global_counter
    if reset:
        global_counter = 0
        return global_counter
    global_counter += 1
    return global_counter


def strict_load(f):
    """Strict variety of cbor2.load that ensures all data is consumed by a single CBOR element."""
    dec = CBORDecoder(f)
    obj = dec.decode()  # Raises CBORDecodeEOF or CBORDecodeError on failure.
    try:
        dec.read(1)
    except CBORDecodeEOF:
        return obj
    else:
        raise CBORDecodeError("Data not fully decoded.")


def strict_loads(b):
    """Strict variety of cbor2.loads that ensures all data is consumed."""
    f = BytesIO(b)
    return strict_load(f)


def hashable(obj):
    """Convert lists to tuples and dicts to frozendicts, recursively, so the object can be used as a
    map key. This matches how cbor2 decodes map keys."""
    if isinstance(obj, (list, tuple)):
        return tuple(hashable(elem) for elem in obj)
    if isinstance(obj, dict):
        return zfrozendict({key: hashable(val) for key, val in obj.items()})
    if isinstance(obj, CBORTag):
        return CBORTag(obj.tag, hashable(obj.value))
    return obj


def is_int(n):
    """Check if a string can be converted to an integer."""
    try:
        int(n)
        return True
    except ValueError:
        return False


def is_float(n):
    """Check if a string can be converted to a float."""
    try:
        float(n)
        return True
    except ValueError:
        return False


def or_none(it, op, default=None):
    """Apply an operation to an iterable, but return None if any element is None."""
    it_list = list(it)
    if None in it_list:
        return default
    return op(it_list)


def sum_or_none(it, default=None):
    """Sum the elements in iterable, but return None if any element is None."""
    return or_none(it, sum, default=default)


def min_or_none(it, default=None):
    """Find the minimum element in iterable, but return None if any element is None."""
    return or_none(it, min, default=default)


def max_or_none(it, default=None):
    """Find the maximum element in iterable, but return None if any element is None."""
    return or_none(it, max, default=default)


def mult_or_none(it, default=None):
    """Multiply the elements in iterable, but return None if any element is None."""
    return or_none(it, prod, default=default)


def c_str_literal(string):
    """Return a C string literal that contains the UTF-8 encoding of string.

    Newline, tab and carriage return become named escapes, for readability. Other bytes outside
    printable ASCII become 3-digit octal escapes, since the C compiler reads a \\x escape until
    the first character that isn't a hex digit."""
    named = {'"': '"', "\\": "\\", "\n": "n", "\t": "t", "\r": "r"}
    chars = []
    prev = None
    for byte in string.encode("utf-8"):
        char = chr(byte)
        if char in named:
            chars.append("\\" + named[char])
        elif char == "?" and prev == "?":
            chars.append("\\?")  # Avoid trigraphs like ??=
        elif 0x20 <= byte < 0x7F:
            chars.append(char)
        else:
            chars.append(f"\\{byte:03o}")
        prev = char
    return '"' + "".join(chars) + '"'


def assign_tmp_str(value):
    """Assign the `value` to a temporary string structure."""
    assert value is not None, "Value cannot be None."
    return f"(tmp_str.value = (uint8_t *){value}, tmp_str.len = sizeof({value}) - 1, &tmp_str)"


def deref_if_not_null(access):
    return access if access == "NULL" else "&" + access


def xcode_args(res, *sargs):
    """Return an argument list for a function call to a encoder/decoder function."""
    if len(sargs) > 0:
        return "state, %s, %s, %s" % ("&(%s)" % res if res != "NULL" else res, sargs[0], sargs[1])
    else:
        return "state, %s" % ("(%s)" % res if res != "NULL" else res)


def xcode_statement(func, *sargs, **kwargs):
    """Return the code that calls a encoder/decoder function with a given arguments."""
    if func is None:
        return "1"
    return "(%s(%s))" % (func, xcode_args(*sargs, **kwargs))


def add_semicolon(decl):
    if len(decl) != 0 and decl[-1][-1] != ";":
        decl[-1] += ";"
    return decl


def struct_ptr_name(mode):
    """Return the name of the struct argument for a given mode."""
    return "result" if mode == "decode" else "input"


def ternary_if_chain(access, names, xcode_strings):
    return "((%s == %s) ? %s%s: %s)" % (
        access,
        names[0],
        xcode_strings[0],
        newl_ind,
        ternary_if_chain(access, names[1:], xcode_strings[1:]) if len(names) > 1 else "false",
    )


def comma_operator(*expressions):
    """Add a C comma operator expression.

    The individual expressions in arguments will be separated by commas.
    "None" expressions are ignored."""
    _expressions = list(e for e in expressions if e is not None)
    if len(_expressions) == 0:
        raise ValueError("comma operator must have at least one expression")
    elif len(_expressions) == 1:
        return _expressions[0]
    else:
        return f"({', '.join(_expressions)})"


val_conversions = {
    (2**64) - 1: "UINT64_MAX",
    (2**63) - 1: "INT64_MAX",
    (2**32) - 1: "UINT32_MAX",
    (2**31) - 1: "INT32_MAX",
    (2**16) - 1: "UINT16_MAX",
    (2**15) - 1: "INT16_MAX",
    (2**8) - 1: "UINT8_MAX",
    (2**7) - 1: "INT8_MAX",
    -(2**63): "INT64_MIN",
    -(2**31): "INT32_MIN",
    -(2**15): "INT16_MIN",
    -(2**7): "INT8_MIN",
}


def val_to_str(val):
    if isinstance(val, bool):
        return str(val).lower()
    elif isinstance(val, Hashable) and val in val_conversions:
        return val_conversions[val]
    return str(val)


def divide_round_up(value, divisor):
    """Divide an integer by another integer, rounding up to the nearest integer."""
    return (value + divisor - 1) // divisor


def create_unicode_escape(chr_num):
    """Create a unicode escape sequence for a given unicode code point.

    Python doesn't support using larger-than-necessary escape sequences,
    e.g. \U00001234 since it can be represented by the smaller \u1234."""

    if chr_num < 256:
        return f"\\x{chr_num:02x}"
    elif chr_num < 65536:
        return f"\\u{chr_num:04x}"
    else:
        return f"\\U{chr_num:08x}"


def resolve_surrogates(surrogate_str):
    r"""Surrogate pairs are a utf-16-specific way of encoding unicode code points larger than 16 bits.

    Surrogates also have an escaped representation which is supported by JSON and CDDL.
    Python doesn't support surrogates, so we need to resolve them to the actual code point.

    The surrogate_str must contain only a single escaped surrogate pair, e.g. "\uD8YY\uDCYY".

    This function returns the resolved code point as a unicode escape sequence, e.g. "\U00XXXXXX".
    """

    return (
        codec_decode(
            surrogate_str, "unicode-escape"
        )  # Resolve the escaped surrogate pair into two characters
        .encode("utf-16", "surrogatepass")  # Encode the (now un-escaped) surrogate pair to utf-16
        .decode(
            "utf-16"
        )  # Decode the utf-16 string, resolving the surrogate pair to the actual character
        .encode("unicode-escape")  # Re-escape the sequence, now as \U00XXXXXX
        .decode("utf-8")  # Decode the utf-8 string to get the final (escaped) string
    )


def process_unicode_escape_sequences(escaped_str):
    r"""Process all supported unicode escape sequences in a string.

    This will not resolve them into the characters, but convert the escape sequences into a
    consistent format that resolve_unicode_escape_sequences() can resolve.
    Each regex below reads one whole escape sequence at a time, from left to right, so the
    second backslash of an escaped backslash (\\) is never read as the start of an escape."""

    hex_digit = r"[\da-fA-F]"

    def process_escape(m):
        r"""Minimize a unicode escape if possible: "\u{XX}", "\u00XX" or "\U000000XX" -> "\xXX",
        and "\u{XXXX}" or "\U0000XXXX" -> "\uXXXX". Resolve "\/" into "/", since Python's
        unicode-escape codec doesn't know it. Return other escapes unchanged."""
        code_point = m.group(1) or m.group(2) or m.group(3)
        if code_point:
            return create_unicode_escape(int(code_point, 16))
        return "/" if m.group(0) == r"\/" else m.group(0)

    step1 = getrp(rf"\\(?:u\{{({hex_digit}+)\}}|u({hex_digit}{{4}})|U({hex_digit}{{8}})|.)").sub(
        process_escape, escaped_str
    )
    # Resolve surrogates since they are not supported in Python or C: "\uD8YY\uDCYY" -> "\U00XXXXXX"
    step2 = getrp(rf"\\(?:(u[dD][89abAB]{hex_digit}{{2}}\\u[dD][c-fC-F]{hex_digit}{{2}})|.)").sub(
        lambda m: resolve_surrogates(m.group(0)) if m.group(1) else m.group(0), step1
    )
    return step2


def find_surrogate(string):
    """Return the first surrogate in string as an escape sequence, or None if there is none.

    Surrogates are only meaningful in UTF-16, and can't be encoded as UTF-8."""
    match = getrp(r"[\ud800-\udfff]").search(string)
    return create_unicode_escape(ord(match.group(0))) if match else None


def resolve_unicode_escape_sequences(val):
    """Resolve all unicode escape sequences in a string into the actual characters.

    This takes care to preserve any existing non-escaped characters already present.
    Some extra processing is needed because of the limitations of Python's unicode-escape codec.
    Raise a CddlParsingError if the result can't be encoded as UTF-8.
    """

    # Escape all non-ascii unicode characters, otherwise "unicode-escape" doesn't work (https://stackoverflow.com/a/24519338/1463246)
    escaped = getrp(r"[\u0080-\U0010FFFF]").sub(lambda m: create_unicode_escape(ord(m.group(0))), val)

    # Resolve all unicode escape sequences
    resolved = codec_decode(escaped, "unicode-escape")
    # process_unicode_escape_sequences() has already turned each surrogate pair into one
    # character, so any surrogate left here has no partner, and can't be encoded as UTF-8.
    surrogate = find_surrogate(resolved)
    if surrogate is not None:
        raise CddlParsingError(
            f"String literal {val} isn't valid Unicode, since it contains the lone "
            f"surrogate {surrogate}."
        )
    return resolved


class CddlParser:
    """Class for parsing CDDL.

    One instance represents one CBOR data item, with a few caveats:
    - For repeated data, one instance represents all repetitions.
    - For "OTHER" types, one instance points to another type definition.
    - For "GROUP" and "UNION" types, there is no separate data item for the instance.
    """

    def __init__(
        self,
        *,
        my_types,
        my_control_groups,
        base_name=None,
        short_names=False,
        base_stem="",
        prototype=None,
    ):
        super(CddlParser, self).__init__()
        self.id_num = None  # Unique ID number. Only populated if needed.
        # The value of the data item. Has different meaning for different
        # types.
        self.value = None
        # The same as self.value, except that the escape sequences of a string literal are
        # resolved into characters.
        self.resolved_value = None
        self.max_value = None  # Maximum value. Only used for numbers and bools.
        self.min_value = None  # Minimum value. Only used for numbers and bools.
        self.max_value_inclusive = True  # Whether the max value is inclusive. Only used for numbers
        self.min_value_inclusive = True  # Whether the min value is inclusive. Only used for numbers
        # The readable label associated with the element in the CDDL.
        self.label = None
        self.min_qty = 1  # The minimum number of times this element is repeated.
        self.max_qty = 1  # The maximum number of times this element is repeated.
        # The size of the element. Only used for integers, byte strings, and
        # text strings.
        self.size = None
        self.min_size = None  # Minimum size.
        self.max_size = None  # Maximum size.
        # Key element. Only for children of "MAP" elements. self.key is of the
        # same class as self.
        self.key = None
        self.is_key = False
        # Whether self.key was set from a bareword ("foo:"), see set_key_or_label().
        self.bareword_key = False
        # The element specified via.cbor or.cborseq(only for byte
        # strings).self.cbor is of the same class as self.
        self.cbor = None
        # Any tags (type 6) to precede the element.
        self.tags = []
        # The CDDL string used to determine the min_qty and max_qty. Not used after
        # min_qty and max_qty are determined.
        self.quantifier = None
        # Sockets are types starting with "$" or "$$". Do not fail if these aren't defined.
        self.is_socket = False
        # If the type has a ".bits <group_name>", this will contain <group_name> which can be looked
        # up in my_control_groups.
        self.bits = None
        # The "type" of the element. This follows the CBOR types loosely, but are more related to
        # CDDL concepts. The possible types are "INT", "UINT", "NINT", "FLOAT", "BSTR", "TSTR",
        # "BOOL", "NIL", "UNDEF", "LIST", "MAP","GROUP", "UNION" and "OTHER". "OTHER" represents a
        # CDDL type defined with '='.
        self.type = None
        # The default value of the element, as provided via the .default operator.
        self.default = None
        # A list of modifiers of any kind to this element.
        # (size, value, range, quantifier, control operator etc.)
        self.modifiers = dict()
        # Whether process_modifiers() has run (it can run early, when another element needs this
        # element's value).
        self.modifiers_processed = False
        self.match_str = ""
        # The CDDL string this element was parsed from. Only used in messages.
        self.cddl_str = ""

        self.my_types = my_types
        self.my_control_groups = my_control_groups
        self.base_name = base_name  # Used as default for self.get_base_name()
        # Stem which can be used when generating an id.
        self.base_stem = base_stem.replace("-", "_")
        self.short_names = short_names
        self.prototype = prototype or self

        if type(self) not in type(self).cddl_regexes:
            self.cddl_regexes_init()

    def post_process(self):
        self.process_modifiers()
        self.post_validate()

    def post_process_control_group(self, name):
        self.post_validate_control_group(name)

    def parse_type(self, name):
        """Parse a member of my_types or my_control_groups, unless it has already been parsed.

        Replace the CDDL string value in my_types or my_control_groups with the parsed element.
        Types are parsed in order, but a type whose value is needed while parsing another type (e.g.
        as a range bound) is parsed then. While being parsed, its value is `_ParseState.BEING_PARSED`.
        """
        types = self.my_types if name in self.my_types else self.my_control_groups
        kind = "type" if types is self.my_types else "control group"
        cddl_string = types[name]
        if cddl_string is _ParseState.BEING_PARSED:
            raise CddlParsingError(f"Circular reference: the value of {name} depends on itself.")
        if not isinstance(cddl_string, str):
            return
        types[name] = _ParseState.BEING_PARSED
        try:
            parsed = self.prototype.parse_one(cddl_string, base_stem=name)
        except CddlParsingError as e:
            e.zcbor_add_note(f"  while parsing {kind} {name}")
            raise
        types[name] = parsed.flatten()[0] if types is self.my_types else parsed

    @classmethod
    def from_cddl(cddl_class, *, cddl_string, prelude=True, **kwargs):
        """Parse all types in cddl_string.

        By default, the standard CDDL prelude (zcbor/prelude.cddl) is appended to cddl_string,
        like the CLI does. Pass prelude=False to leave it out, e.g. if cddl_string already
        includes it.
        """
        prelude_names = ()
        if prelude:
            prelude_string = PRELUDE_PATH.read_text(encoding="utf-8")
            prelude_names = cddl_class.get_types(prelude_string).keys()
            cddl_string += linesep + prelude_string
        type_strings = cddl_class.get_types(cddl_string, prelude_names=prelude_names)

        # Separate type_strings as keys in two dicts, one dict for strings that start with &( which
        # are special control operators for .bits, and one dict for all the regular types.
        my_types = {my_type: val for my_type, val in type_strings.items() if not val.startswith("&(")}
        my_control_groups = {my_cg: val for my_cg, val in type_strings.items() if val.startswith("&(")}

        # Template for parsing the types in my_types. All the parameters are passed on to the
        # instances created from this prototype, except for base_stem, which is overridden.
        prototype = cddl_class(
            my_types=my_types, my_control_groups=my_control_groups, **kwargs, base_stem=""
        )

        # Parse the definitions, replacing the each string with a
        # CodeGenerator instance.
        for my_type in type_strings:
            prototype.parse_type(my_type)

        counter(True)

        # Check that all type references point to defined types.
        for my_type in my_types:
            my_types[my_type].check_references(my_type)
        for my_control_group in my_control_groups:
            my_control_groups[my_control_group].check_references(my_control_group, "control group")

        # post_validate all the definitions. Control groups go first, since a .default value is
        # checked against the mask of its element's control group.
        for my_control_group in my_control_groups:
            my_control_groups[my_control_group].post_process_control_group(my_control_group)
        for my_type in my_types:
            my_types[my_type].post_process()
        # Find which types can match zero CBOR items: start with none, and recompute until nothing
        # changes. This handles recursive types, and doesn't follow the same references repeatedly.
        empty_types = dict.fromkeys(my_types, False)
        while (new := {n: t.can_be_empty(empty_types) for n, t in my_types.items()}) != empty_types:
            empty_types = new
        for my_type in my_types:
            my_types[my_type].warn_unreachable_choices(my_type, empty_types)
            my_types[my_type].warn_empty_range(my_type)
        # All elements share the prototype, so they can reach empty_types through it.
        prototype.empty_types = empty_types

        return CddlTypes(my_types, my_control_groups)

    @staticmethod
    def strip_comments(instr):
        """Strip CDDL comments (';') from the string."""
        outstr = ""
        mstr = instr[:]
        while mstr:
            m = getrp(delimited(rcomment, named="inside", only_quotes=True)).match(mstr)
            if m is None:
                outstr += mstr
                mstr = ""
            else:
                outstr += m.group("item")
                mstr = getrp(delimited(rcomment, only_quotes=True)).sub("", mstr, count=1)
        return outstr

    @staticmethod
    def resolve_backslashes(instr):
        """Replace escaped newlines with spaces."""
        return getrp(r"\\\n").sub(" ", instr)

    @classmethod
    def get_types(cls, cddl_string, prelude_names=()):
        """Returns a dict containing multiple typename=>string

        prelude_names are the types defined in the prelude, if it was appended to cddl_string.
        They are used for giving a hint in the error message for duplicate types."""
        instr = cls.strip_comments(cddl_string)
        instr = cls.resolve_backslashes(instr)
        type_regex = (
            r"(\s*?\$?\$?([\w-]+)\s*(\/{0,2})=\s*(.*?)(?=(\Z|\s*\$?\$?[\w-]+\s*\/{0,2}=(?!\>))))"
        )
        result = defaultdict(lambda: "")
        types = [
            (key, value, slashes)
            for (_1, key, slashes, value, _2) in getrp(type_regex, S | M).findall(instr)
        ]
        for key, value, slashes in types:
            if slashes:
                result[key] += slashes
                result[key] += value
                result[key] = result[key].lstrip(slashes)  # strip from front
            else:
                if key in result:
                    hint = (
                        f" ({key} is also defined in the CDDL prelude, which is included by "
                        "default. Pass prelude=False (CLI: --no-prelude) if your CDDL already "
                        "includes it.)"
                        if key in prelude_names
                        else ""
                    )
                    raise CddlParsingError(f"Duplicate CDDL type found: {key}{hint}")
                result[key] = value
        return dict(result)

    backslash_quotation_mark = r"\""

    def generate_base_name(self):
        """Generate a (hopefully) unique and descriptive name"""
        byte_multi = 8 if self.type in ["INT", "UINT", "NINT", "FLOAT"] else 1

        # The first non-None entry is used:
        raw_name = (
            # The label is the default if present:
            self.label
            # Name a key/value pair by its key type or string value:
            or (self.key.value if self.key and self.key.type in ["TSTR", "OTHER"] else None)
            # Name a string by its expected value:
            or (
                f"{self.value.replace(self.backslash_quotation_mark, '')}_{self.type.lower()}"
                if self.type == "TSTR" and self.value is not None
                else None
            )
            # Name an integer by its expected value:
            or (
                f"{self.type.lower()}{abs(self.value)}"
                if self.type in ["UINT", "NINT", "BOOL"] and self.value is not None
                else None
            )
            # Name a type by its type name
            or (next((key for key, value in self.my_types.items() if value == self), None))
            # Name a control group by its name
            or (next((key for key, value in self.my_control_groups.items() if value == self), None))
            # Name an instance by its type:
            or (self.value + "_m" if self.type == "OTHER" else None)
            # Name a list by its first element:
            or (
                self.value[0].get_base_name() + "_l"
                if self.type in ["LIST", "GROUP"] and self.value
                else None
            )
            # Name a cbor-encoded bstr by its expected cbor contents:
            or (
                (self.cbor.value + "_bstr")
                if self.cbor and self.cbor.type in ["TSTR", "OTHER"]
                else None
            )
            # Name a key value pair by its key (regardless of the key type)
            or ((self.key.generate_base_name() + self.type.lower()) if self.key else None)
            # Name an element by its minimum/maximum "size" (if the min == the max)
            or (
                f"{self.type.lower()}{self.min_size * byte_multi}"
                if (self.min_size is not None) and self.min_size == self.max_size
                else None
            )
            # Name an element by its minimum/maximum "size" (if the min != the max)
            or (
                f"{self.type.lower()}{self.min_size * byte_multi}-{self.max_size * byte_multi}"
                if (self.min_size is not None) and (self.max_size is not None)
                else None
            )
            # Name an element by its type. If it has tags, include them in the name:
            or ("".join(f"t{t}" for t in self.tags) + self.type.lower())
        ).replace("-", "_")

        # Make the name compatible with C variable names
        # (don't start with a digit, don't use accented letters or symbols other than '_')
        name_regex = getrp(r"[a-zA-Z_][a-zA-Z\d_]*")
        if name_regex.fullmatch(raw_name) is None:
            latinized_name = getrp(r"[^a-zA-Z\d_]").sub("", raw_name)
            if name_regex.fullmatch(latinized_name) is None:
                # Add '_' if name starts with a digit or is empty after removing accented chars.
                latinized_name = "_" + latinized_name
            assert (
                name_regex.fullmatch(latinized_name) is not None
            ), f"Couldn't make '{raw_name}' valid. '{latinized_name}' is invalid."
            return latinized_name
        return raw_name

    def get_base_name(self):
        """Base name used for functions, variables, and typedefs."""
        if not self.base_name:
            self.set_base_name(self.generate_base_name())
        return self.base_name

    def set_base_name(self, base_name):
        """Set an explicit base name for this element."""
        self.base_name = base_name.replace("-", "_")

    def recurse(self, func, with_default=False, with_modifiers=False):
        """Recursively apply a function to this element and its children, key, cbor and default.

        with_modifiers also applies it to the elements given to control operators, except .bits,
        whose value names a control group, and .cbor/.cborseq, which are visited as self.cbor.
        """

        def func_wrapper(elem):
            """Wrapper to add error context to any CddlParsingError raised by func."""
            try:
                func(elem)
            except CddlParsingError as e:
                e.zcbor_add_note(f"  while processing ({func.__name__}) element {elem.get_base_name()}")
                raise

        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            for child in self.value:
                func_wrapper(child)
        if self.cbor:
            func_wrapper(self.cbor)
        if self.key:
            func_wrapper(self.key)
        if with_default and self.default:
            func_wrapper(self.default)
        if with_modifiers:
            for mod, val in self.modifiers.items():
                if mod not in (".bits", ".cbor", ".cborseq") and isinstance(val, CddlParser):
                    func_wrapper(val)

    def init_kwargs(self):
        """Return the kwargs that should be used to initialize a new instance of this class.

        Note: This is used for reinitializing self, as well as instantiating new instances.
        """
        return {
            "my_types": self.my_types,
            "my_control_groups": self.my_control_groups,
            "short_names": self.short_names,
            "base_stem": self.base_stem,
            "prototype": self.prototype,
        }

    def mrepr(self, newline):
        """Human readable representation."""
        reprstr = ""
        if self.quantifier:
            reprstr += self.quantifier
        if self.label:
            reprstr += self.label + ":"
        for tag in self.tags:
            reprstr += f"#6.{tag}"
        if self.key:
            reprstr += "(" + repr(self.key) + ") => "
        if self.is_unambiguous():
            reprstr += "/"
        if self.is_unambiguous_repeated():
            reprstr += "/"
        reprstr += self.type
        if self.size:
            reprstr += "(%d)" % self.size
        if newline:
            reprstr += "\n"
        if self.value:
            reprstr += pformat(self.value, indent=4, width=1)
        if self.cbor:
            reprstr += " cbor: " + repr(self.cbor)
        return reprstr.replace("\n", "\n    ")

    def has_known_value(self):
        """Whether this element's value is known, from a literal or .eq."""
        return self.type in self.eq_types and self.value is not None

    def is_unambiguous_value(self):
        """Whether this element is a non-compound value that can be known a priori."""
        return (
            self.type in ["NIL", "UNDEF", "ANY"]
            or self.has_known_value()
            or (self.type == "OTHER" and self.my_types[self.value].is_unambiguous())
        )

    def is_unambiguous_repeated(self):
        """Whether the repeated part of this element is known a priori."""
        return (
            self.is_unambiguous_value()
            and (self.key is None or self.key.is_unambiguous_repeated())
            or (self.type in ["LIST", "GROUP", "MAP"] and len(self.value) == 0)
            or (
                self.type in ["LIST", "GROUP", "MAP"]
                and all((child.is_unambiguous() for child in self.value))
            )
        )

    def is_unambiguous(self):
        """Whether or not we can know the exact encoding of this element a priori."""
        return self.is_unambiguous_repeated() and (self.min_qty == self.max_qty)

    def can_multiply_qty(self, min_qty, max_qty):
        """Whether repeating this element min_qty to max_qty times can be expressed as a
        single quantifier, i.e. there are no gaps in the resulting range of repetitions."""
        if self.min_qty <= 1 or min_qty == max_qty:
            return True
        if self.max_qty is None:
            return min_qty >= 1
        return (min_qty + 1) * self.min_qty <= min_qty * self.max_qty + 1

    def multiply_qty(self, min_qty, max_qty):
        """Combine an outer quantifier with this element's own, e.g. '* (? x)' becomes '* x'."""
        was_optional = (self.min_qty, self.max_qty) == (0, 1)
        self.min_qty *= min_qty
        self.max_qty = mult_or_none((self.max_qty, max_qty))
        if was_optional and ".default" in self.modifiers and (self.min_qty, self.max_qty) != (0, 1):
            raise CddlParsingError(
                "zcbor does not support .default on an optional element inside a repetition, "
                "e.g. * (? uint .default 3): a default can't apply to a repetition."
            )
        if (min_qty, max_qty) != (1, 1):
            self.quantifier = {(0, 1): "?", (0, None): "*", (1, None): "+"}.get(
                (self.min_qty, self.max_qty), f"{self.min_qty}*{self.max_qty or ''}"
            )
            self.modifiers["quantifier"] = self.quantifier

    def merge_modifiers(self, other):
        """merge this element's modifier list with another element's. Error if duplicates."""
        for modifier, value in other.modifiers.items():
            if modifier not in ("value", "quantifier"):
                self.add_modifier(modifier, value, no_duplicates=(modifier != "tag"))

    def _flatten(self):
        """Recursively flatten children, key, and cbor elements."""
        new_value = []
        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            for child in self.value:
                new_value.extend(child.flatten(allow_multi=self.type != "UNION"))
            self.value = new_value
        if self.key:
            self.key = self.key.flatten()[0]
        if self.cbor:
            self.cbor = self.cbor.flatten()[0]
        if self.default:
            self.default = self.default.flatten()[0]

    def flatten(self, allow_multi=False):
        """Remove unneccessary abstractions, like single-element groups or unions."""
        self._flatten()
        if self.type == "OTHER" and self.is_socket and self.value not in self.my_types:
            return []
        if (
            self.type in ["GROUP", "UNION"]
            and (len(self.value) == 1)
            and self.value[0].can_multiply_qty(self.min_qty, self.max_qty)
        ):
            self.value[0].multiply_qty(self.min_qty, self.max_qty)
            if not self.value[0].label:
                self.value[0].label = self.label
            self.value[0].merge_modifiers(self)
            if not self.value[0].key:
                self.value[0].key = self.key
            self.value[0].is_key = self.is_key
            self.value[0].tags[:0] = self.tags  # Outer tags come first.
            self.value[0].default = self.default
            if self.type == "GROUP":
                self.value[0].cddl_str = self.cddl_str
            return self.value
        elif allow_multi and self.type in ["GROUP"] and self.min_qty == 1 and self.max_qty == 1:
            return self.value
        else:
            return [self]

    def enforce_no_modifier(self, name, exceptions=set()):
        """Raise an error if any modifier is present."""
        disallowed = set(self.modifiers.keys()) - exceptions
        if len(disallowed) > 0:
            raise CddlParsingError(f"{name} cannot have: {', '.join(disallowed)}.")

    def unpack_value(self, value, name, check=None):
        """Strip any indirections to get the actual value.

        check, if given, is called with the actual value, so its errors get the same notes, which
        name the types that were unpacked.
        """
        already_unpacked = set()
        # The types whose values are being unpacked, for error notes.
        type_names = []
        try:
            while value.type == "OTHER" or (value.type == "GROUP" and len(value.value) == 1):
                value.enforce_no_modifier(name, exceptions={"value"})
                type_name = None
                if value.type == "OTHER":
                    type_name = value.value
                    if type_name not in self.my_types:
                        raise self.unknown_type_error(type_name, self.my_control_groups)
                    self.parse_type(type_name)
                    value = self.my_types[type_name]
                else:
                    value = value.value[0]
                assert isinstance(value, CddlParser), f"Unknown type {value}."
                if id(value) in already_unpacked:
                    raise CddlParsingError(f"Circular reference detected when unpacking {name}.")
                already_unpacked.add(id(value))
                if type_name is not None:
                    type_names.append(type_name)
            # The value's modifiers must be processed before the check, e.g. so that 5 .size 1 is
            # just 5.
            value.process_modifiers()
            if check:
                check(value)
        except CddlParsingError as e:
            for type_name in reversed(type_names):
                e.zcbor_add_note(f"  while resolving type {type_name}")
            raise

        return value

    def extract_unambiguous_val(self, in_obj, name, valid_types=("UINT",)):
        """Extract a number value (float or integer), and check its validity."""

        def check(obj):
            obj.enforce_no_modifier(name, exceptions={"value"})
            if obj.value is None:
                raise CddlParsingError(f"{name} must be unambiguous.")
            if obj.type not in valid_types:
                raise CddlParsingError(f"{name} must be one of {valid_types}, got {obj.type}.")

        return self.unpack_value(in_obj, name, check)

    def set_num_range(self, range_str):
        """Extract the minimum and maximum values from a range string and populate self.

        Set the self.type and self.min_value and self.max_value based on the input string.
        The range string is on the form "min..max" or "min...max".
        """
        if range_str.count("..") != 1:
            raise CddlParsingError(f"Must have exactly one range specifier '..'/'...': {range_str}")

        def get_part(s):
            try:
                return self.extract_unambiguous_val(
                    self.parse_one(s), "Range value", valid_types=("UINT", "NINT", "FLOAT")
                )
            except CddlParsingError as e:
                e.zcbor_add_note(f"  while parsing range bound {s.strip()}")
                raise

        min_val_obj, max_val_obj = map(get_part, range_str.replace("...", "..").split(".."))
        inc_end = "..." not in range_str
        minv, maxv = min_val_obj.value, max_val_obj.value

        if (min_val_obj.type, max_val_obj.type).count("FLOAT") == 1:
            raise CddlParsingError(f"Range values must both be int or both float.")
        new_type = min_val_obj.type if min_val_obj.type == max_val_obj.type else "INT"

        self.type_and_range(new_type, minv, maxv, inc_end)

    def set_min_value(self, min_value, inclusive):
        """Set self.min_value, unless the current minimum is tighter."""
        if self.min_value is not None and (
            self.min_value > min_value
            or (self.min_value == min_value and (inclusive or not self.min_value_inclusive))
        ):
            return
        self.min_value = min_value
        self.min_value_inclusive = inclusive

    def set_max_value(self, max_value, inclusive):
        """Set self.max_value, unless the current maximum is tighter."""
        if self.max_value is not None and (
            self.max_value < max_value
            or (self.max_value == max_value and (inclusive or not self.max_value_inclusive))
        ):
            return
        self.max_value = max_value
        self.max_value_inclusive = inclusive

    def int_bounds(self, type_range=None):
        """The lowest and highest values allowed by the integer value bounds, both inclusive.

        With type_range (min, max), the values are also limited to that range. Without it, None
        for an unbounded side."""
        lowest = None if self.min_value is None else self.min_value + (not self.min_value_inclusive)
        highest = None if self.max_value is None else self.max_value - (not self.max_value_inclusive)
        if type_range is not None:
            type_min, type_max = type_range
            lowest = type_min if lowest is None else max(type_min, lowest)
            highest = type_max if highest is None else min(type_max, highest)
        return lowest, highest

    def value_bounds(self):
        """The min and max value bounds, e.g. Bounds(Bound(">=", 0), Bound("<", 10)) for 0...10."""
        min_bound = max_bound = None
        if self.min_value is not None:
            min_bound = Bound(">=" if self.min_value_inclusive else ">", self.min_value)
        if self.max_value is not None:
            max_bound = Bound("<=" if self.max_value_inclusive else "<", self.max_value)
        return Bounds(min_bound, max_bound)

    def extract_ineq_val(self, obj):
        """Extract an inequality constraint (<, <=, >, >=) from a parsed element.

        and check that it is valid and compatible with the current element."""
        if self.type not in ("FLOAT", "INT", "UINT", "NINT"):
            raise CddlParsingError(f"Inequality value must be applied to a number, got {self.type}")

        ineq = self.extract_unambiguous_val(
            obj, "Inequality value", valid_types=("FLOAT", "UINT", "NINT")
        )
        if self.type == "INT":
            if ineq.type not in ("NINT", "UINT"):
                raise CddlParsingError(
                    f"Inequality value for integer must be UINT or NINT, got {ineq.type}."
                )
        elif self.type in ("UINT", "NINT") and ineq.type != self.type:
            raise CddlParsingError(
                f"Inequality value for integer must be same type ({self.type}), got {ineq.type}."
            )
        return ineq

    def enforce_no_duplicate_modifier(self, modifier):
        """Raise an error if the given modifier is already present."""
        if modifier in self.modifiers:
            raise CddlParsingError(f"Element already has {modifier}.")

    def add_modifier(self, modifier, val=None, no_duplicates=True):
        """Add a modifier to this element. If no_duplicates, fail if modifier already exists."""
        if no_duplicates:
            self.enforce_no_duplicate_modifier(modifier)
        self.modifiers[modifier] = val

    ops = (".size", ".gt", ".lt", ".ge", ".le", ".eq", ".default", ".cbor", ".cborseq", ".bits")

    def add_control_op(self, modstring):
        """Add a dot modifier to this element."""
        parsed = getrp(r"^(?P<mod>\.[a-z]+)\s+(?P<modval>.+)$").match(modstring)
        if not parsed:
            raise CddlParsingError(f"Invalid modifier string: {modstring}")
        mod, modval = parsed.group("mod"), parsed.group("modval")
        if mod not in self.ops:
            raise CddlParsingError(f"Invalid control operator: '{mod}'")
        if self.type is None:
            raise CddlParsingError(f"Cannot have {mod} before type")
        modval = self.parse_one(modval)
        self.add_modifier(mod, modval)
        if mod not in self.deferred_mod_processors:
            self.mod_processors[mod](self, modval)

    def type_and_value(self, new_type, value_generator=lambda: None):
        """Set the self.type and self.value of this element."""
        if self.type is not None:
            raise CddlParsingError("Cannot have two types: %s, %s" % (self.type, new_type))
        if new_type is None:
            raise TypeError("Cannot set None as type")
        if new_type == "UNDEFINED":
            new_type = "UNDEF"

        self.type = new_type
        self.set_value(value_generator)

    def set_value(self, value_generator):
        """Set the value of this element.

        value_generator must be a function that returns the value of the element."""
        value = value_generator()
        if value is not None:
            if self.value is not None:
                raise CddlParsingError(
                    f"Attempting to set value ({value}) when a value ({self.value}) already exists"
                )
            self.add_modifier("value", value)
        self.value = value

        if self.type == "OTHER" and self.value.startswith("$"):
            self.value = self.value.lstrip("$")
            self.is_socket = True

        self.resolved_value = self.value
        if self.type in ["BSTR", "TSTR"]:
            if value is not None:
                self.value = process_unicode_escape_sequences(value)
                self.resolved_value = resolve_unicode_escape_sequences(self.value)
                self.size = len(self.resolved_value.encode("utf-8"))
        if self.type in ["UINT", "NINT"]:
            if value is not None:
                check_cbor_int(value)
                self.size = sizeof(value)
                self.set_min_value(value, True)
                self.set_max_value(value, True)
        if self.type == "NINT":
            self.set_max_value(-1, True)

    eq_types = ("INT", "UINT", "NINT", "BSTR", "TSTR", "FLOAT", "BOOL")
    default_types = eq_types + ("UNION",)

    def set_eq(self, value):
        """Set the value of this element (provided via '.eq')."""
        if not self.type in self.eq_types:
            raise CddlParsingError(f"zcbor does not support .eq values for the {self.type} type")
        value = self.extract_unambiguous_val(value, ".eq value", valid_types=self.eq_types)

        if not self.type == value.type:
            if not (self.type == "INT" and value.type in ["UINT", "NINT"]):
                raise CddlParsingError(
                    f"Type of .eq value does not match type of element. ({self.type} != {value.type})"
                )
        self.set_value(lambda: value.value)

    def check_known_value(self, mod):
        """Check that the known value (literal or .eq) is within the bounds, after applying mod."""
        error = self.bounds_error(self.resolved_value)
        if error is not None:
            name = ".eq value" if ".eq" in self.modifiers else "Value"
            constraint = self.modifiers[mod]
            constraint = constraint if mod == "range" else f"{mod} {constraint.cddl_str}"
            raise CddlParsingError(f"{name} {self.value} doesn't satisfy {constraint}. {error}.")

    def bounds_error(self, value):
        """Return a message if value is outside this element's value or length bounds, else None."""
        if self.type in ["UINT", "INT", "NINT", "FLOAT"]:
            if self.min_value is not None and not (
                value >= self.min_value if self.min_value_inclusive else value > self.min_value
            ):
                return f"Minimum value: {self.min_value}" + (
                    "" if self.min_value_inclusive else " (exclusive)"
                )
            if self.max_value is not None and not (
                value <= self.max_value if self.max_value_inclusive else value < self.max_value
            ):
                return f"Maximum value: {self.max_value}" + (
                    "" if self.max_value_inclusive else " (exclusive)"
                )
        if self.type in ["TSTR", "BSTR"]:
            if isinstance(value, str):
                # .size counts the bytes of the encoded string (RFC 8610 3.8.1).
                value = value.encode("utf-8")
            if self.min_size is not None and len(value) < self.min_size:
                return f"Minimum length: {self.min_size}"
            if self.max_size is not None and len(value) > self.max_size:
                return f"Maximum length: {self.max_size}"
        return None

    def value_range_is_empty(self):
        """Whether the value bounds of this number exclude every value.

        Such a type is valid, and matches nothing (RFC 8610 2.2.2.1)."""
        if self.type not in ("INT", "UINT", "NINT", "FLOAT") or self.value is not None:
            return False
        min_value, min_inc = self.min_value, self.min_value_inclusive
        max_value, max_inc = self.max_value, self.max_value_inclusive
        if self.type != "FLOAT":
            # Bound the integer by the range of its CBOR type, and make the bounds inclusive.
            cbor_min = 0 if self.type == "UINT" else -(2**64)
            cbor_max = -1 if self.type == "NINT" else UINT64_MAX
            min_value, max_value = self.int_bounds((cbor_min, cbor_max))
            min_inc = max_inc = True
        if min_value is None or max_value is None:
            return False
        return min_value > max_value or (min_value == max_value and not (min_inc and max_inc))

    def match_elem(self, other):
        """Whether this element matches another element for the purposes of .default."""
        self_unp = self.unpack_value(self, ".default")
        if (self_unp.type != other.type) or (self_unp.modifiers.keys() != other.modifiers.keys()):
            return False
        if self_unp.type in ["INT", "UINT", "NINT", "FLOAT", "BSTR", "TSTR", "BOOL", "NIL", "UNDEF"]:
            return self_unp.resolved_value == other.resolved_value
        if self_unp.type in ["GROUP", "LIST", "MAP"]:
            if len(self_unp.value) != len(other.value):
                return False
            return all((c1.match_elem(c2) for c1, c2 in zip(self_unp.value, other.value)))
        return False

    def find_matching_child(self, val_to_match):
        """Find the child of this union/group that matches the given value.

        Abstractions are removed for the purposes of comparing. The first matching child is returned
        with abstractions in place, or None if no matching child is found."""

        assert self.type in ["GROUP", "UNION", "MAP", "LIST"]
        for c in self.value:
            if c.is_unambiguous() and c.match_elem(val_to_match):
                return c
        return None

    def set_default(self, value):
        """Set the default value of this element (provided via '.default')."""
        if self.type not in self.default_types:
            raise CddlParsingError(f"zcbor does not support .default values for the {self.type} type")
        if self.min_qty != 0 or self.max_qty != 1:
            raise CddlParsingError("zcbor currently supports .default only with the ? quantifier.")

        if self.type == "UNION":
            default = self.unpack_value(value, ".default")
            default_child = self.find_matching_child(default)
            if not default_child:
                raise CddlParsingError(".default value does not match any member of the union.")
            default = default_child
        else:
            default = self.extract_unambiguous_val(value, ".default", valid_types=self.default_types)
            if self.type != default.type:
                if not (self.type == "INT" and default.type in ["UINT", "NINT"]):
                    raise CddlParsingError(
                        f"Type of .default value does not match type of element. "
                        f"({self.type} != {default.type})"
                    )

        self.default = default

    mod_processors = {
        ".gt": lambda m_self, v: m_self.set_min_value(m_self.extract_ineq_val(v).value, False),
        ".ge": lambda m_self, v: m_self.set_min_value(m_self.extract_ineq_val(v).value, True),
        ".lt": lambda m_self, v: m_self.set_max_value(m_self.extract_ineq_val(v).value, False),
        ".le": lambda m_self, v: m_self.set_max_value(m_self.extract_ineq_val(v).value, True),
        ".size": lambda m_self, v: m_self.set_size_op(v),
        ".eq": lambda m_self, v: m_self.set_eq(v),
        ".default": lambda m_self, v: m_self.set_default(v),
        ".cbor": lambda m_self, v: m_self.set_cbor(v),
        ".cborseq": lambda m_self, v: m_self.set_cborseq(v),
        ".bits": lambda m_self, v: m_self.set_bits(v),
    }
    # In the order they are applied. .eq comes first, so that the value is known when .size and the
    # bounds are applied. Then .size, so that the other bounds can tighten it.
    deferred_mod_processors = (".eq", ".size", ".gt", ".ge", ".lt", ".le", ".default")
    # The attributes that .size and the bounds set.
    bounds_attrs = (
        "size",
        "min_size",
        "max_size",
        "min_value",
        "min_value_inclusive",
        "max_value",
        "max_value_inclusive",
    )

    def process_modifiers(self):
        """Process the modifiers of this element, applying their effects to the element.

        For a known value (literal or .eq), .size and the bounds only check the value, and are then
        dropped, so that e.g. 5 .size 1 is the same as 5.
        """
        if self.modifiers_processed:
            return
        self.modifiers_processed = True
        checks = []
        for mod in self.deferred_mod_processors:
            if mod not in self.modifiers:
                continue
            # With a known value, .size and the bounds aren't needed: they are only checked
            # against the value and then dropped. A float's .size is its precision, so it's kept.
            is_check = (
                self.has_known_value()
                and mod in (".size", ".gt", ".ge", ".lt", ".le")
                and not (mod == ".size" and self.type == "FLOAT")
            )
            if is_check and not checks:
                # The bounds are saved before the first check and restored after the last one, so
                # the checks don't narrow them. .eq and a float's .size, whose effects are kept,
                # always come before the first check (see deferred_mod_processors).
                bounds_before_checks = {attr: getattr(self, attr) for attr in self.bounds_attrs}
            self.mod_processors[mod](self, self.modifiers[mod])
            if is_check:
                self.check_known_value(mod)
                checks.append(mod)
            elif mod == ".eq" and "range" in self.modifiers:
                self.check_known_value("range")  # The range is applied when parsing.
        if checks:
            for attr, val in bounds_before_checks.items():
                setattr(self, attr, val)
            for mod in checks:
                del self.modifiers[mod]

        self.recurse(self.__class__.process_modifiers, with_default=True)

    def type_and_range(self, new_type, min_val, max_val, inc_end=True):
        """Set the self.type, self.min_value and self.max_value of this element. For use during CDDL
        parsing.
        """
        if new_type not in ["INT", "UINT", "NINT", "FLOAT"]:
            raise ValueError("Only integers (not %s) can have range" % (new_type,))
        if min_val == max_val and inc_end:
            return self.type_and_value(new_type, lambda: min_val)
        self.type = new_type
        self.set_min_value(min_val, True)
        self.set_max_value(max_val, inc_end)
        self.add_modifier("range", f"{min_val}{'..' if inc_end else '...'}{max_val}")

    def float_with_size(self, float_variant):
        """Set the type and size or size range of a float ("floatX" or "floatX-Y") element"""
        self.type_and_value("FLOAT")
        if "-" in float_variant:
            self.set_size_range(*map(lambda numstr: int(numstr) // 8, float_variant.split("-")))
        else:
            self.set_size(int(float_variant) // 8)

    def set_label(self, label):
        """Set the self.label of this element. For use during CDDL parsing."""
        if self.type is not None:
            raise CddlParsingError("Cannot have label after type: " + label)
        self.label = label

    def set_quantifier(self, quantifier):
        """Set the self.quantifier, self.min_qty, and self.max_qty of this element"""
        if self.type is not None:
            raise CddlParsingError("Cannot have quantifier after type: " + quantifier)

        quantifier_mapping = [
            (r"\?", lambda mo: (0, 1)),
            (r"\*", lambda mo: (0, None)),
            (r"\+", lambda mo: (1, None)),
            (
                r"(.*?)\*\*?(.*)",
                lambda mo: (int(mo.groups()[0] or "0", 0), int(mo.groups()[1] or "0", 0) or None),
            ),
        ]

        self.quantifier = quantifier
        self.add_modifier("quantifier", quantifier)
        for reg, handler in quantifier_mapping:
            match_obj = getrp(reg).match(quantifier)
            if match_obj:
                self.min_qty, self.max_qty = handler(match_obj)
                return
        raise CddlParsingError("invalid quantifier: %s" % quantifier)

    def check_size(self, size):
        """Check if the size is valid for this element."""
        if self.type in ["INT", "UINT", "NINT"]:
            if size not in range(9):
                raise CddlParsingError(f"Integers must have size from 0 to 8, not {size}.")
        if self.type == "FLOAT":
            if size not in [2, 4, 8]:
                raise CddlParsingError("Floats must have 2, 4 or 8 bytes of precision.")
        if self.type in ["BSTR", "TSTR"]:
            if size < 0:
                raise CddlParsingError("Size cannot be negative: %d" % size)

    def enforce_sizeable(self):
        if self.type not in ["BSTR", "TSTR", "INT", "UINT", "NINT", "FLOAT"]:
            raise CddlParsingError(".size cannot be applied to %s" % self.type)

    def set_size(self, size):
        """Set the self.size of this element.

        This will also set the self.minValue and self.max_value of UINT types.
        """
        self.enforce_sizeable()
        self.check_size(size)
        if self.type in ["INT", "UINT", "NINT"]:
            self.set_int_size_bounds(size)
        elif self.type in ["BSTR", "TSTR", "FLOAT"]:
            self.set_size_range(size, size)
        self.size = size

    def set_int_size_bounds(self, size):
        """Limit the value of this integer to fit in size bytes.

        For INT and NINT, this is the range of the C integer type of that size.
        """
        value = 256**size
        if self.type == "INT":
            self.set_max_value((value >> 1) - 1, True)
        if self.type == "UINT":
            self.set_max_value(value - 1, True)
        if self.type in ["INT", "NINT"]:
            self.set_min_value(-(value >> 1), True)

    def set_size_range(self, min_size, max_size_in, inc_end=True):
        """Set self.min_size and self.max_size.

        Only strings and floats have these. Integers are limited by their values instead.
        """
        self.enforce_sizeable()
        max_size = max_size_in if inc_end else max_size_in - 1

        if (min_size and min_size < 0 or max_size and max_size < 0) or (
            None not in [min_size, max_size] and min_size > max_size
        ):
            raise CddlParsingError(
                f"Size range must be non-negative and min <= max (got: min {min_size}, max {max_size})"
            )

        self.set_min_size(min_size)
        self.set_max_size(max_size)

    def set_size_op(self, size_op):
        """Set the size or size range of this element based on a parsed .size operator.

        The size_op can be either a single value or a range.
        """
        sval = self.unpack_value(size_op, ".size operator value")
        if "value" in sval.modifiers:
            self.set_size(self.extract_unambiguous_val(sval, ".size").value)
        elif "range" in sval.modifiers:
            sval.enforce_no_modifier(".size range", exceptions={"range"})
            if self.type in ["INT", "UINT", "NINT"]:
                raise CddlParsingError(
                    f".size with a range is not supported for {self.type.lower()} (RFC 8610 defines "
                    ".size on integers only as uint .size N). Use a range of values instead."
                )
            if sval.type == "FLOAT":
                raise CddlParsingError(".size range must be integers, got FLOAT.")
            self.set_size_range(sval.min_value, sval.max_value, inc_end=sval.max_value_inclusive)
        else:
            raise CddlParsingError(".size operator must have a literal value or range.")

    def set_min_size(self, min_size):
        """Set self.min_size."""
        if min_size is None:
            return
        self.check_size(min_size)
        if self.min_size is not None and self.min_size >= min_size:
            return
        self.min_size = min_size

    def set_max_size(self, max_size):
        """Set self.max_size."""
        if max_size is None:
            return
        if self.max_size is not None and self.max_size <= max_size:
            return
        self.check_size(max_size)
        self.max_size = max_size

    def set_cbor(self, cbor):
        """Set the self.cbor of this element. For use during CDDL parsing."""
        if self.type != "BSTR":
            raise CddlParsingError(".cbor and .cborseq must be used with bstr.")
        self.cbor = cbor

    def set_cborseq(self, cborseq):
        self.set_cbor(cborseq)
        self.cbor.max_qty = None

    def set_bits(self, bits):
        """Set the self.bits of this element. For use during CDDL parsing."""
        if self.type != "UINT":
            raise CddlParsingError(".bits must be used with uint.")
        if bits.type != "OTHER":
            raise CddlParsingError(".bits value must be a type reference.")
        self.bits = bits

    def set_key(self, keystr):
        """Set the self.key of this element. For use during CDDL parsing."""
        key = self.parse_one(keystr)
        if self.key is not None:
            raise CddlParsingError(f"Cannot have two keys: {self.key} and {key}")
        if key.type == "GROUP":
            raise CddlParsingError(
                "A key cannot be a group because it might represent more than 1 type."
            )
        self.key = key
        key.is_key = True
        self.add_modifier("key")

    def set_key_or_label(self, key_or_label):
        """Set the self.label OR self.key of this element.

        In the CDDL "foo: bar", foo can be either a label or a key depending on whether it is in a
        map. This code uses a slightly different method for choosing between label and key.
        If the string is recognized as a type, it is treated as a key. For use during CDDL parsing.
        """
        if key_or_label in self.my_types:
            self.set_key(key_or_label)
            assert self.key.type == "OTHER", "This should only be able to produce an OTHER key."
            self.bareword_key = True
            if self.label is None:
                self.set_label(key_or_label)
        else:
            self.set_label(key_or_label)

    def bareword_keys_to_labels(self, members):
        """Make bareword keys ("foo:") of list members into labels.

        In a list, "foo:" is always a label, even if foo is also the name of a type.
        Recurses into inline groups and unions. For use during CDDL parsing.
        """
        for member in members:
            if member.bareword_key:
                member.key = None
                member.bareword_key = False
                del member.modifiers["key"]
            if member.type in ["GROUP", "UNION"]:
                self.bareword_keys_to_labels(member.value)
        return members

    def add_tag(self, tag):
        self.add_modifier("tag", no_duplicates=False)
        self.tags.append(int(tag))
        check_cbor_int(self.tags[-1], "Tag")

    # A dict with lists of regexes and their corresponding handlers.
    # This is a dict in case multiple inheritors of CddlParser are used at once, in which case
    # they may have slightly different handlers.
    cddl_regexes = dict()

    def cddl_regexes_init(self):
        """Initialize the cddl_regexes dict"""
        match_uint = r"(0x[0-9a-fA-F]+|0o[0-7]+|0b[01]+|\d+)"  # Matches unsigned integers in decimal, hexadecimal, octal, or binary
        match_nint = r"(-" + match_uint + ")"

        self_type = type(self)

        # The following regexes match different CDDL constructs. The order of the list
        # implements the operator precendence defined in the CDDL spec (section 3.11).
        self_type.cddl_regexes[self_type] = [
            (
                # Union (//)
                delimited(r"//.+"),
                lambda m_self, s: m_self.type_and_value(
                    "UNION",
                    lambda: m_self.parse(s, delimited(r"(//|\Z)", named="inside")),
                ),
            ),
            (
                # Group (,)
                delimited(r",.*"),
                lambda m_self, s: m_self.type_and_value(
                    "GROUP",
                    lambda: m_self.parse(s, delimited(r"(,|\Z)", named="inside")),
                ),
            ),
            # Quantifiers (*, +, ?, n*m, n* or *m):
            (r"(([+*?])|(" + match_uint + r"\*\*?" + match_uint + r"?))", self_type.set_quantifier),
            # Simple key or label ('word:'):
            (r"(?P<item>[^\W\d][\w-]*)\s*:", self_type.set_key_or_label),
            # All other key possibilities (anything followed by '=>' or ':'):
            (delimited(r"(\s*(=>)|:)", named="inside"), self_type.set_key),
            (
                # Union (/)
                delimited(r"/.+"),
                lambda m_self, s: m_self.type_and_value(
                    "UNION",
                    lambda: m_self.parse(s, delimited(r"(/|\Z)", named="inside")),
                ),
            ),
            # These 5 match contents enclosed by (), [], and {}, ' or ":
            (
                rbracket,
                lambda m_self, s: m_self.type_and_value(
                    "LIST", lambda: m_self.bareword_keys_to_labels(m_self.parse_members(s))
                ),
            ),
            (rparen, lambda m_self, s: m_self.type_and_value("GROUP", lambda: m_self.parse_members(s))),
            (rcurly, lambda m_self, s: m_self.type_and_value("MAP", lambda: m_self.parse_members(s))),
            (rquote, lambda m_self, s: m_self.type_and_value("BSTR", lambda: s)),
            (rdquote, lambda m_self, s: m_self.type_and_value("TSTR", lambda: s)),
            (
                r"(uint|nint|int|float|bstr|tstr|bool|nil|undefined|any)(?![\w-])",
                lambda m_self, type_str: m_self.type_and_value(type_str.upper()),
            ),
            (r"float(?P<item>(16|32|64|16-32|32-64))?(?![\w-])", self_type.float_with_size),
            (
                # Control operators with leading period (e.g. .size, .gt, etc)
                rf"\.[a-z]+\s+.+",
                lambda m_self, s: [
                    m_self.add_control_op(m)
                    for m in self.partition_str(s, delimited(r"(?=\.[a-z]|\Z)", named="outside"))
                ],
            ),
            (delimited(r"\.\.\.?.+"), lambda m_self, srange: m_self.set_num_range(srange)),
            (r"-?\d*\.\d+", lambda m_self, num: m_self.type_and_value("FLOAT", lambda: float(num))),
            (match_nint, lambda m_self, num: m_self.type_and_value("NINT", lambda: int(num, 0))),
            (match_uint, lambda m_self, num: m_self.type_and_value("UINT", lambda: int(num, 0))),
            (r"true(?!\w)", lambda m_self, _: m_self.type_and_value("BOOL", lambda: True)),
            (r"false(?!\w)", lambda m_self, _: m_self.type_and_value("BOOL", lambda: False)),
            (r"#6\.(?P<item>\d+)", self_type.add_tag),
            # Reference to other type:
            (r"(\$?\$?[\w-]+)", lambda m_self, oth: m_self.type_and_value("OTHER", lambda: oth)),
        ]

    def get_value(self, instr):
        """Parse `instr` (string) as CDDL and apply it to self.

        The parsing is done by iterating through the regexes in self.cddl_regexes in order,
        and invoking the corresponding handler when a match is found.

        This function is recursive, so if a nested element ("MAP"/"LIST"/"UNION"/"GROUP") is
        encountered, the corresponding handler will directly or indirectly call parse_one(), which
        creates new elements, and calls get_value on those elements with the appropriate substring
        of `instr`. The resulting element(s) are added to self.value as a list.
        Likewise, if a key or cbor definition is encountered, a new element will be created via
        parse_one() and assigned to self.key or self.cbor.
        """
        types = type(self).cddl_regexes[type(self)]

        # Keep parsing until a comma, or to the end of the string.
        while instr != "":
            match_obj = None
            for reg, handler in types:
                instr = instr.lstrip()
                match_obj = getrp(reg).match(instr)
                if match_obj:
                    try:
                        match_str = match_obj.group("item")
                    except IndexError:
                        match_str = match_obj.group(0)
                    try:
                        handler(self, match_str)
                    except CddlParsingError as e:
                        e.zcbor_add_note(f"  while parsing CDDL: '{match_obj.group(0)}'")
                        raise
                    self.match_str += match_str
                    old_len = len(instr)
                    instr = getrp(reg).sub("", instr, count=1).lstrip()
                    if old_len == len(instr):
                        raise CddlParsingError("empty match")
                    break

            if not match_obj:
                raise CddlParsingError("Could not parse this: '%s'" % instr)

        if not self.type:
            raise CddlParsingError("No proper value while parsing: %s" % instr)

        # Return the unparsed part of the string.
        return instr.strip()

    def has_key(self):
        """For checking whether this element has a key (i.e. that it is a valid "MAP" child)

        This must have some recursion since CDDL allows the key to be hidden
        behind layers of indirection.
        """
        ret = (
            self.key is not None
            or (self.type == "OTHER" and self.my_types[self.value].has_key())
            or (
                self.type in ["GROUP", "UNION"]
                and (self.value and all(child.has_key() for child in self.value))
            )
        )
        return ret

    def has_key_or_is_empty(self):
        """Like has_key(), but also true for groups where all members are empty groups or have
        keys, possibly via indirection. Empty groups add no entries, so they can be used in maps.
        """
        return (
            self.has_key()
            or (self.type == "OTHER" and self.my_types[self.value].has_key_or_is_empty())
            or (self.type == "GROUP" and all(child.has_key_or_is_empty() for child in self.value))
        )

    def is_valid_map_elem(self) -> tuple[bool, str]:
        """For checking whether this element meets the conditions for being a valid map element.

        This can be overridden by subclasses to further validate keys.
        Returns a tuple with the result and an error message.
        """
        if not self.has_key_or_is_empty():
            return False, f"Missing map key"
        return True, ""

    @classmethod
    def unknown_type_error(cls, name, my_control_groups, kind="type"):
        """Return an error for a reference to a type name that is not in my_types."""
        if name in my_control_groups:
            return CddlParsingError(
                f"{name} is a choice from group (&(...)), which zcbor only supports with .bits, "
                "not as a type."
            )
        msg = f"Unknown {kind}: {name}"
        if name in cls.get_types(PRELUDE_PATH.read_text(encoding="utf-8")):
            msg += (
                f" ({name} is defined in the CDDL prelude, which was left out with --no-prelude "
                "or prelude=False)"
            )
        return CddlParsingError(msg)

    def check_references(self, name, kind="type"):
        """Check that all type names referenced by this type or control group are defined.

        This is called on a whole type or control group (kind), named name.
        _check_references() is the recursive part.
        """
        try:
            self._check_references()
        except CddlParsingError as e:
            e.zcbor_add_note(f"  while checking references in {kind} {name}")
            raise

    def _check_references(self):
        """Check that all type names referenced by this element are defined.

        This is recursive, so it checks all its children + key + cbor + control operator values.
        """
        if self.type == "OTHER" and self.value not in self.my_types:
            raise self.unknown_type_error(self.value, self.my_control_groups)
        if self.bits is not None and self.bits.value not in self.my_control_groups:
            bits_name = self.bits.value
            if bits_name in self.my_types:
                raise CddlParsingError(
                    f".bits must reference a control group (&(...)), but {bits_name} is a type."
                )
            raise CddlParsingError(f"Unknown control group: {bits_name}")
        self.recurse(self.__class__._check_references, with_modifiers=True)

    def post_validate(self):
        """Function for performing validations that must be done after all parsing is complete.

        This is recursive, so it will post_validate all its children + key + cbor.
        """
        # Validation of this element.
        if self.type in ["LIST", "MAP"]:
            invalid_elems = [child for child in self.value if not child.is_valid_map_elem()[0]]
            if self.type == "MAP" and invalid_elems:
                raise CddlParsingError(
                    "Map member(s) are invalid:\n"
                    + "\n".join([f"{str(c)}: {c.is_valid_map_elem()[1]}" for c in invalid_elems])
                )
            child_keys = [child for child in self.value if child.has_key()]
            if self.type == "LIST" and child_keys:
                raise CddlParsingError(
                    str(self)
                    + linesep
                    + "List member(s) cannot have key: "
                    + str(child_keys)
                    + " pointing to "
                    + str([self.my_types[elem.value] for elem in child_keys if elem.type == "OTHER"])
                )
        if self.type == "LIST":
            for child in self.value[:-1]:
                if child.type == "ANY":
                    if child.min_qty != child.max_qty:
                        raise CddlParsingError(
                            f"ambiguous quantity of 'any' is not supported in list, "
                            + f"except as last element: {str(child)}"
                        )
        if self.type == "UNION" and len(self.value) > 1:
            if any(
                ((not child.key and child.type == "ANY") or (child.key and child.key.type == "ANY"))
                for child in self.value
            ):
                raise CddlParsingError(
                    "'any' inside union is not supported since it would always be triggered."
                )
        if self.type == "BSTR":
            if None not in (self.cbor, self.default):
                raise CddlParsingError(f"zcbor does not support .default and .cbor(seq) together")
        if self.default is not None and self.type != "UNION":
            self.post_validate_default()

        # Validation of child elements.
        self.recurse(self.__class__.post_validate, with_default=True)

    def can_be_empty(self, empty_types):
        """Whether this element can match zero CBOR items, e.g. because it is optional.

        empty_types tells whether each type in my_types can match zero CBOR items. References to
        other types are looked up there instead of being followed.
        """
        if self.min_qty == 0:
            return True
        elif self.key or self.tags:
            return False
        elif self.type == "GROUP":
            return all(child.can_be_empty(empty_types) for child in self.value)
        elif self.type == "UNION":
            return any(child.can_be_empty(empty_types) for child in self.value)
        elif self.type == "OTHER":
            return empty_types[self.value]
        return False

    def warn_unreachable_choices(self, type_name, empty_types):
        """Warn about choice alternatives that make the alternatives after them unreachable.

        Choices are tried in order, and the first alternative that matches is chosen (RFC 8610,
        Appendix A), so an alternative that can match nothing always matches.

        empty_types is as for can_be_empty().

        This is recursive, so it will check all its children + key + cbor.
        """
        if self.type == "UNION":
            alt = next((c for c in self.value[:-1] if c.can_be_empty(empty_types)), None)
            if alt is not None:
                warnings.warn(
                    f"{type_name}: the choice alternative '{alt.short_cddl_str()}' can match nothing, "
                    "so the alternatives after it are never matched (CDDL choices are tried in order).",
                    CddlWarning,
                )
        self.recurse(lambda elem: elem.warn_unreachable_choices(type_name, empty_types))

    def warn_empty_range(self, type_name):
        """Warn about numbers whose value bounds exclude every value. This is recursive."""
        if self.value_range_is_empty():
            warnings.warn(
                f"{type_name}: '{self.short_cddl_str()}' can't match any value (the range is empty).",
                CddlWarning,
            )
        self.recurse(lambda elem: elem.warn_empty_range(type_name))

    def short_cddl_str(self):
        """The CDDL string of this element on one line, shortened for messages."""
        cddl_str = " ".join(self.cddl_str.split())
        return cddl_str if len(cddl_str) <= 50 else cddl_str[:47] + "..."

    def post_validate_default(self):
        """Check that the .default value satisfies the restrictions of this element.

        This is done here and not in set_default(), since set_default() can run while the CDDL is
        still being parsed (when another type needs this element's value, e.g. as a range bound),
        and then the element's .bits control group may not be parsed yet.
        A union's default is always one of its members, so it is not checked here.
        """
        default = self.default.resolved_value

        def error(msg):
            raise CddlParsingError(f".default value {default!r} {msg}")

        if self.value is not None and default != self.resolved_value:
            error(f"does not match the element's value ({self.resolved_value!r}).")
        bounds_error = self.bounds_error(default)
        if bounds_error is not None:
            error(f"doesn't satisfy the element's bounds. {bounds_error}.")
        if self.bits:
            mask = self.bits_mask()
            if default & ~mask:
                error(f"has bits outside the element's .bits mask ({bin(mask)}).")
        if self.type == "FLOAT":
            max_size = self.max_size or 8
            try:
                float_bits_classes[max_size](default)
            except ValueError:
                error(f"doesn't fit in the element's largest float size (float{max_size * 8}).")

    @staticmethod
    def is_bit_number(member):
        """Whether a control group member is valid, i.e. a literal bit number of a uint (0 to 63)."""
        return member.type == "UINT" and member.value is not None and 0 <= member.value < 64

    def bits_mask(self):
        """The mask of the bits allowed by this element's .bits control group."""
        return sum(1 << c.value for c in self.my_control_groups[self.bits.value].value)

    def post_validate_control_group(self, name):
        if self.type != "GROUP":
            raise CddlParsingError(f"control groups must be of GROUP type, got {self.type}.")
        labels = {}  # The label of the member that has each bit number.
        for c in self.value:
            label = c.label or c.cddl_str
            if not self.is_bit_number(c):
                raise CddlParsingError(
                    f"{label} in control group {name} must be a literal bit number from 0 to 63."
                )
            if c.value in labels:
                raise CddlParsingError(
                    f"{labels[c.value]} and {label} in control group {name} both have bit number "
                    f"{c.value}."
                )
            labels[c.value] = label

    def partition_str(self, instr, elem_regex):
        """Partition `instr` into a list of strings, each matching `elem_regex`"""
        instr = instr.strip()
        parts = []
        pos = 0
        for m in getrp(elem_regex).finditer(instr):
            if m.start() != pos:
                raise CddlParsingError(f"Unexpected characters '{instr[pos:m.start()]}'")
            pos = m.end()
            parts.append(m.group("item").strip())
        if pos != len(instr):
            raise CddlParsingError(f"Unexpected characters '{instr[pos:]}'")
        return parts

    def parse(self, instr, elem_regex):
        """Parses entire `instr` and returns a list of CddlParser instances."""
        return [self.parse_one(elem) for elem in self.partition_str(instr, elem_regex)]

    def parse_one(self, instr, base_stem=None):
        """Parses instr and returns one object, failing if instr wasn't fully consumed.

        If base_stem is provided, it will be used instead of self.base_stem.
        """
        kwargs = self.init_kwargs()
        if base_stem is not None:
            kwargs["base_stem"] = base_stem
        value = type(self)(**kwargs)
        value.cddl_str = instr.strip()

        try:
            remainder = value.get_value(instr.strip().lstrip("&"))
            if remainder != "":
                raise CddlParsingError(f"Extra characters found: '{remainder}'")
        except CddlParsingError as e:
            e.zcbor_add_note(f"  while parsing CDDL: '{instr}'")
            raise
        return value

    def parse_members(self, instr):
        """Parse the members of a GROUP, LIST, or MAP, which are separated by commas."""
        if instr.strip() == "":
            return []
        child = self.parse_one(instr)
        if child.type == "GROUP" and child.modifiers.keys() == {"value"}:
            return child.value
        return [child]

    def __repr__(self):
        return self.mrepr(False)


c_keywords = [
    "alignas",
    "alignof",
    "atomic_bool",
    "atomic_int",
    "auto",
    "bool",
    "break",
    "case",
    "char",
    "complex",
    "const",
    "constexpr",
    "continue",
    "default",
    "do",
    "double",
    "else",
    "enum",
    "extern",
    "false",
    "float",
    "for",
    "goto",
    "if",
    "imaginary",
    "inline",
    "int",
    "long",
    "noreturn",
    "nullptr",
    "register",
    "restrict",
    "return",
    "short",
    "signed",
    "sizeof",
    "static",
    "static_assert",
    "struct",
    "switch",
    "thread_local",
    "true",
    "typedef",
    "typeof",
    "typeof_unqual",
    "union",
    "unsigned",
    "void",
    "volatile",
    "while",
]


c_keywords_underscore = [
    "_Alignas",
    "_Alignof",
    "_Atomic",
    "_BitInt",
    "_Bool",
    "_Complex",
    "_Decimal128",
    "_Decimal32",
    "_Decimal64",
    "_Generic",
    "_Imaginary",
    "_Noreturn",
    "_Pragma",
    "_Static_assert",
    "_Thread_local",
]


class CddlXcoder(CddlParser):
    def var_name(self):
        """Base name to build variable names from."""
        return self.id()

    def set_base_names(self):
        """Recursively set the base names of this element's children, keys, and cbor elements."""
        if self.cbor:
            self.cbor.set_base_name(self.var_name().strip("_") + "_cbor")
        if self.key:
            self.key.set_base_name(self.var_name().strip("_") + "_key")

        self.recurse(self.__class__.set_base_names)

    def post_process(self):
        super().post_process()
        self.set_base_names()

    def optional_quantifier(self):
        """Whether the element has the "optional" quantifier ('?')."""
        return self.min_qty == 0 and isinstance(self.max_qty, int) and self.max_qty <= 1

    def present_var_condition(self):
        """Whether to include a "present" variable for this element."""
        return self.optional_quantifier()

    def count_var_condition(self):
        """Whether this element can occur more than once, so it is xcoded with
        zcbor_multi_*(). Whether it has a "count" member is count_member_condition()."""
        return (not isinstance(self.max_qty, int)) or self.max_qty > 1

    def count_member_condition(self):
        """Whether this element's count needs a member variable of its own.

        An unambiguous element (e.g. 2*2 5) always has its exact count, and needs no storage.
        """
        return self.count_var_condition() and not self.is_unambiguous()

    def multi_var_condition(self):
        """Whether any extra variables are to be included for this element outside
        of repetitions.
        Also, whether this element must involve a call to multi_xcode(), i.e. unless
        it's repeated exactly once.
        """
        return self.present_var_condition() or self.count_var_condition()

    def is_cbor(self):
        """Whether to include a "cbor" variable for this element."""
        return (self.type not in ["NIL", "UNDEF", "ANY"]) and (
            (self.type != "OTHER") or (self.my_types[self.value].is_cbor())
        )

    def cbor_var_condition(self):
        """Whether to include a "cbor" variable for this element."""
        return (self.cbor is not None) and self.cbor.is_cbor()

    def choice_var_condition(self):
        """Whether to include a "choice" variable for this element."""
        return self.type == "UNION"

    def reduced_key_var_condition(self):
        """Whether this specific type is a key."""
        if self.key is not None:
            return True
        return False

    def key_var_condition(self):
        """Whether to include a "key" variable for this element."""
        if self.reduced_key_var_condition():
            return True
        if self.type == "OTHER" and self.my_types[self.value].key_var_condition():
            return True
        # The following branch is not strictly needed, but gives errors if removed because
        # of limitations in the repeated_single_func_impl_condition() function.
        # The branch was tested and omitted in key_member_condition().
        if (
            self.type in ["GROUP", "UNION"]
            and len(self.value) >= 1
            and self.value[0].reduced_key_var_condition()
        ):
            return True
        return False

    def key_member_condition(self):
        """Whether this element's key needs a member variable of its own.

        A key that is a literal (e.g. the "image" in `"image" => uint`) is matched
        directly by the generated code and needs no storage.
        """
        if self.reduced_key_var_condition():
            return not self.key.is_unambiguous()
        if self.type == "OTHER" and self.my_types[self.value].key_member_condition():
            return True
        return False


class CddlValidationError(Exception):
    detail = ""  # The message without the "Data did not decode correctly" wrapper.


class KeyTuple(tuple):
    """Subclass of tuple for holding key,value pairs.

    This is to make it possible to use isinstance() to separate it from other tuples."""

    def __new__(cls, *in_tuple):
        return super(KeyTuple, cls).__new__(cls, *in_tuple)


class DataTranslator(CddlXcoder):
    """Convert data between CBOR, JSON and YAML, and validate against the provided CDDL.

    Decode and validate CBOR into Python structures to be able to make Python scripts that
    manipulate CBOR code.
    """

    def __init__(self, default_max_qty=defaults["default_max_qty_validate"], **kwargs):
        """Redefinition to give different default for default_max_qty."""
        self.default_max_qty = default_max_qty
        super(DataTranslator, self).__init__(**kwargs)
        self.stored_id = None

    def init_kwargs(self):
        """Override the init_kwargs() function."""
        return {
            **(super().init_kwargs()),
            "default_max_qty": self.default_max_qty,
        }

    @staticmethod
    def format_obj(obj):
        """Format a Python object for printing by adding newlines and indentation.

        format_obj can be used by the user."""
        formatted = pformat(obj)
        out_str = ""
        indent = 0
        new_line = True
        for c in formatted:
            if new_line:
                if c == " ":
                    continue
                new_line = False
            out_str += c
            if c in "[(":
                indent += 1
            if c in ")]" and indent > 0:
                indent -= 1
            if c in "[(,":
                out_str += linesep
                out_str += "  " * indent
                new_line = True
        return out_str

    def id(self):
        """Override the id() function.

        If the name starts with an underscore, prepend an 'f',
        since namedtuple() doesn't support identifiers that start with an underscore.
        """
        if self.stored_id is None:
            self.stored_id = getrp(r"\A_").sub("f_", self.get_base_name())
        return self.stored_id

    def _decode_assert(self, test, msg=""):
        """Check a condition and raise a CddlValidationError if not."""
        if not test:
            if callable(msg):
                msg = msg()
            e = CddlValidationError(f"Data did not decode correctly {'(' + msg + ')' if msg else ''}")
            e.detail = msg
            raise e

    def _raise_union_error(self, errors):
        """Raise a CddlValidationError with the errors of all the union's members, one per line."""
        raise CddlValidationError(
            f"No matches for union: {self}" + "".join("\n" + indent(e, "  ") for e in errors)
        )

    def _check_tag(self, obj):
        """Check that the data has the expected tags, outermost first, and no unexpected ones.

        Return the data without the checked tags.
        """
        for i, tag in enumerate(self.tags):
            self._decode_assert(
                isinstance(obj, CBORTag) and obj.tag == tag,
                lambda: f"Expected tags ({self.tags[i:]}), but "
                + (f"got tag ({obj.tag})." if isinstance(obj, CBORTag) else "none present."),
            )
            obj = obj.value
        # Any further tags belong to a referenced type, or to the data if ANY.
        while isinstance(obj, CBORTag) and self.type == "ANY":
            obj = obj.value
        self._decode_assert(
            not isinstance(obj, CBORTag) or self.type in ["OTHER", "GROUP", "UNION"],
            lambda: f"Tag ({obj.tag}) not expected for {self}",
        )
        return obj

    _exp_types = {
        "UINT": (int,),
        "INT": (int,),
        "NINT": (int,),
        "FLOAT": (float, FloatBits),
        "TSTR": (str,),
        "BSTR": (bytes,),
        "NIL": (type(None),),
        "UNDEF": (type(undefined),),
        "BOOL": (bool,),
        "LIST": (tuple, list),
        "MAP": (dict, zfrozendict),
    }
    # ANY accepts all of the types above.
    _exp_types["ANY"] = tuple(dict.fromkeys(t for types in _exp_types.values() for t in types))

    def _expected_type(self):
        """Return our expected python type as returned by cbor2."""
        return self._exp_types[self.type]

    def _check_type(self, obj):
        """Check that the decoded object has the correct type."""
        if self.type not in ["OTHER", "GROUP", "UNION"]:
            exp_type = self._expected_type()
            # cbor2 < 6 decodes simple values to CBORSimpleValue, which is a subclass of tuple, so
            # it must not be taken as an array.
            simple_as_list = self.type == "LIST" and isinstance(obj, CBORSimpleValue)

            self._decode_assert(
                isinstance(obj, exp_type) and not simple_as_list,
                lambda: f"{str(self)}: Wrong type ({type(obj)}) of {str(obj)}, expected {str(exp_type)}",
            )
            if self.type == "TSTR":
                # A string from JSON or YAML can contain surrogates, which UTF-8 can't encode.
                surrogate = find_surrogate(obj)
                self._decode_assert(
                    surrogate is None,
                    lambda: f"{str(self)}: Text string isn't valid Unicode, since it contains the "
                    f"lone surrogate {surrogate}.",
                )
            if self.type in ["INT", "UINT", "NINT"]:
                # cbor2 gives a Python int for both uint and nint, and bool is a subclass of int, so
                # check the CBOR type here: bool for bools, uint for values >= 0, and nint for
                # values < 0.
                cbor_type = "bool" if isinstance(obj, bool) else "uint" if obj >= 0 else "nint"
                allowed = {"INT": ("uint", "nint"), "UINT": ("uint",), "NINT": ("nint",)}[self.type]
                self._decode_assert(
                    cbor_type in allowed,
                    lambda: f"{str(self)}: Wrong type ({cbor_type}) of {str(obj)}, expected {self.type.lower()}",
                )

    def _check_value(self, obj):
        """Check that the decode value conforms to the restrictions in the CDDL."""
        if (
            self.type in ["UINT", "INT", "NINT", "FLOAT", "TSTR", "BSTR", "BOOL"]
            and self.value is not None
        ):
            value = self.resolved_value
            if self.type == "BSTR":
                value = value.encode("utf-8")
            self._decode_assert(
                value == obj,
                lambda: f"{obj} should have value {value} according to {self.var_name()}",
            )
        error = self.bounds_error(obj)
        self._decode_assert(error is None, lambda: error)
        if self.type == "UINT":
            if self.bits:
                mask = self.bits_mask()
                self._decode_assert(not (obj & ~mask), lambda: "Allowed bitmask: " + bin(mask))

    def _check_key(self, obj):
        """Check that the object is not a KeyTuple, which would mean it's not properly processed."""
        self._decode_assert(
            not isinstance(obj, KeyTuple), lambda: "Unexpected key found: (key,value)=" + str(obj)
        )

    def _flatten_obj(self, obj):
        """Recursively remove intermediate objects that have single members. Keep lists as is."""
        if isinstance(obj, tuple) and len(obj) == 1:
            return self._flatten_obj(obj[0])
        return obj

    def _flatten_list(self, name, obj):
        """Return the contents of a list if it has a single member and the same name as us."""
        if (
            isinstance(obj, list)
            and len(obj) == 1
            and (isinstance(obj[0], list) or isinstance(obj[0], tuple))
            and len(obj[0]) == 1
            and hasattr(obj[0], name)
        ):
            return [obj[0][0]]
        return obj

    def _construct_obj(self, my_list, do_decode):
        """Construct a namedtuple object from my_list. my_list contains tuples of name/value.

        Also, attempt to flatten redundant levels of abstraction.
        """
        if not do_decode:
            return None
        if my_list == []:
            return None
        names, values = tuple(zip(*my_list))
        if len(values) == 1:
            values = (self._flatten_obj(values[0]),)
        values = tuple(self._flatten_list(names[i], values[i]) for i in range(len(values)))
        assert not any(
            (isinstance(elem, KeyTuple) for elem in values)
        ), f"KeyTuple not processed: {values}"
        return namedtuple("_", names)(*values)

    def _add_if(self, my_list, obj, do_decode, expect_key=False, name=None):
        """Add construct obj and add it to my_list if relevant.

        Also, process any KeyTuples present.
        """
        if expect_key and self.type == "OTHER" and self.key is None:
            self.my_types[self.value]._add_if(my_list, obj, do_decode)
            return
        if self.is_unambiguous():
            return
        if isinstance(obj, list):
            for i in range(len(obj)):
                if isinstance(obj[i], KeyTuple):
                    retvals = list()
                    self._add_if(retvals, obj[i], do_decode)
                    obj[i] = self._construct_obj(retvals, do_decode)
                if self.type == "BSTR" and self.cbor_var_condition() and isinstance(obj[i], bytes):
                    assert all(
                        (isinstance(o, bytes) for o in obj)
                    ), """Unsupported configuration for cbor bstr. If a list contains a
CBOR-formatted bstr, all elements must be bstrs. If not, it is a programmer error."""
        if isinstance(obj, KeyTuple):
            key, obj = obj
            if key is not None:
                self.key._add_if(my_list, key, do_decode, name=self.var_name() + "_key")
        if self.type == "BSTR" and self.cbor_var_condition():
            # If a bstr is CBOR-formatted, add both the string and the decoding of the string here
            if isinstance(obj, list) and all((isinstance(o, bytes) for o in obj)):
                # One or more bstr in a list (i.e. it is optional or repeated)
                my_list.append((name or self.var_name(), [self._decode_cbor_bstr(o) for o in obj]))
                my_list.append(((name or self.var_name()) + "_bstr", obj))
                return
            if isinstance(obj, bytes):
                my_list.append((name or self.var_name(), self._decode_cbor_bstr(obj)))
                my_list.append(((name or self.var_name()) + "_bstr", obj))
                return
        my_list.append((name or self.var_name(), obj))

    def _decode_cbor_bstr(self, bstr):
        """Decode the contents of a CBOR-formatted bstr (.cbor) according to self.cbor.
        CddlValidationError if the contents are not valid CBOR, since the outer data is valid."""
        try:
            cbor_obj = loads(bstr)
        except CBORDecodeError as e:
            self._decode_assert(False, f"Invalid CBOR in .cbor bstr: {e}")
        return self.cbor.decode_obj(cbor_obj, True)

    def _iter_is_empty(self, it):
        """Throw CddlValidationError if iterator is not empty.

        This consumes one element if present.
        """
        try:
            val = next(it)
        except StopIteration:
            return True
        raise CddlValidationError(
            f"Iterator not consumed while parsing \n{self}\nRemaining elements:\n elem: "
            + "\n elem: ".join(str(elem) for elem in ([val] + list(it)))
        )

    def _iter_next(self, it):
        """Get next element from iterator, throw CddlValidationError instead of StopIteration."""
        try:
            next_obj = next(it)
            return next_obj
        except StopIteration:
            raise CddlValidationError("Iterator empty")

    def _decode_single_obj(self, obj, do_decode):
        """Decode single CDDL value, excluding repetitions"""
        self._check_key(obj)
        obj = self._check_tag(obj)
        self._check_type(obj)
        self._check_value(obj)
        if self.type in (
            "UINT",
            "INT",
            "NINT",
            "FLOAT",
            "TSTR",
            "BSTR",
            "BOOL",
            "NIL",
            "UNDEF",
            "ANY",
        ):
            return obj
        elif self.type == "OTHER":
            return self.my_types[self.value]._decode_single_obj(obj, do_decode)
        elif self.type == "LIST":
            retval = list()
            child_val = iter(obj)
            for child in self.value:
                ret = child._decode_full(child_val, do_decode)
                child_val, child_obj = ret
                child._add_if(retval, child_obj, do_decode)
            self._iter_is_empty(child_val)
            return self._construct_obj(retval, do_decode)
        elif self.type == "MAP":
            retval = list()
            child_val = iter(KeyTuple(item) for item in obj.items())
            for child in self.value:
                child_val, child_key_val = child._decode_full(child_val, do_decode)
                child._add_if(retval, child_key_val, do_decode, expect_key=True)
            self._iter_is_empty(child_val)
            return self._construct_obj(retval, do_decode)
        elif self.type == "UNION":
            retval = list()
            errors = list()
            for child in self.value:
                try:
                    child_obj = child._decode_single_obj(obj, do_decode)
                    child._add_if(retval, child_obj, do_decode)
                    retval.append(("union_choice", child.var_name()))
                    return self._construct_obj(retval, do_decode)
                except CddlValidationError as c:
                    errors.append(c.detail or str(c))
            self._raise_union_error(errors)
        assert False, "Unexpected type: " + self.type

    def _handle_key(self, next_obj, do_decode):
        """Decode key and value in the form of a KeyTuple"""
        self._decode_assert(
            isinstance(next_obj, KeyTuple),
            lambda: f"Expected key: {self.key} value=" + pformat(next_obj),
        )
        key, obj = next_obj
        key_res = self.key._decode_single_obj(key, do_decode)
        obj_res = self._decode_single_obj(obj, do_decode)
        res = KeyTuple((key_res if not self.key.is_unambiguous() else None, obj_res))
        return res

    def _decode_obj(self, it, do_decode):
        """Decode single CDDL value, excluding repetitions.

        May consume 0 to n CBOR objects via the iterator.
        """
        my_list = list()
        if self.key is not None:
            it, it_copy = tee(it)
            key_res = self._handle_key(self._iter_next(it_copy), do_decode)
            return it_copy, key_res
        if self.tags:
            # A tagged element is always a single CBOR object (the tag). Fail here if the tag is
            # missing, since the OTHER and UNION cases below don't check this element's tags.
            it, it_copy = tee(it)
            maybe_tag = self._iter_next(it_copy)
            self._decode_assert(
                isinstance(maybe_tag, CBORTag),
                lambda: f"Expected tags ({self.tags}), but none present.",
            )
            tag_res = self._decode_single_obj(maybe_tag, do_decode)
            return it_copy, tag_res
        if self.type == "OTHER" and self.key is None:
            return self.my_types[self.value]._decode_full(it, do_decode)
        elif self.type == "GROUP":
            my_list = list()
            child_it = it
            for child in self.value:
                child_it, child_obj = child._decode_full(child_it, do_decode)
                if child.key is not None:
                    child._add_if(my_list, child_obj, do_decode, expect_key=True)
                else:
                    child._add_if(my_list, child_obj, do_decode)
            ret = (child_it, self._construct_obj(my_list, do_decode))
        elif self.type == "UNION":
            my_list = list()
            child_it = it
            errors = list()
            for child in self.value:
                try:
                    child_it, it_copy = tee(child_it)
                    child_it, child_obj = child._decode_full(child_it, do_decode)
                    child._add_if(my_list, child_obj, do_decode)
                    my_list.append(("union_choice", child.var_name()))
                    ret = (child_it, self._construct_obj(my_list, do_decode))
                    break
                except CddlValidationError as c:
                    errors.append(c.detail or str(c))
                    child_it = it_copy
            else:
                self._raise_union_error(errors)
        else:
            ret = (it, self._decode_single_obj(self._iter_next(it), do_decode))
        return ret

    def _decode_full(self, it, do_decode):
        """Decode single CDDL value, with repetitions.

        May consume 0 to n CBOR objects via the iterator.
        """
        if self.multi_var_condition():
            retvals = []
            for i in range(self.min_qty):
                it, retval = self._decode_obj(it, do_decode)
                retvals.append(retval if not self.is_unambiguous_repeated() else None)
            try:
                max_qty = self.max_qty if self.max_qty is not None else self.default_max_qty
                for i in range(max_qty - self.min_qty):
                    it, it_copy = tee(it)
                    it, retval = self._decode_obj(it, do_decode)
                    retvals.append(retval if not self.is_unambiguous_repeated() else None)
            except CddlValidationError:
                it = it_copy
            return it, retvals
        else:
            ret = self._decode_obj(it, do_decode)
            return ret

    def decode_obj(self, obj, do_decode):
        """CBOR object => python object"""
        it = iter([obj])
        _, decoded = self._decode_full(it, do_decode)
        self._iter_is_empty(it)
        return decoded

    def decode_str_yaml(self, yaml_str, yaml_compat=False, canonical=False):
        """YAML => python object. decode_str_yaml can be used by the user."""
        yaml_obj = yaml_load(yaml_str)
        obj = self._from_yaml_obj(yaml_obj, canonical) if yaml_compat else yaml_obj
        self.validate_obj(obj)
        return self.decode_obj(obj, True)

    def decode_str(self, cbor_str):
        """CBOR bytestring => python object"""
        cbor_obj = loads(cbor_str)
        return self.decode_obj(cbor_obj, True)

    def validate_obj(self, obj):
        """Validate CBOR object against CDDL. Exception if not valid."""
        self.decode_obj(obj, False)
        return True

    def validate_str(self, cbor_str):
        """Validate CBOR bytestring against CDDL. Exception if not valid."""
        cbor_obj = loads(cbor_str)
        return self.validate_obj(cbor_obj)

    def _from_yaml_obj(self, obj, can):
        """Convert object from YAML/JSON (with special dicts for bstr, tag etc) to CBOR object
        that cbor2 understands.
        """
        if isinstance(obj, list):
            if len(obj) == 1 and obj[0] == "zcbor_undefined":
                return undefined
            return [self._from_yaml_obj(elem, can) for elem in obj]
        elif isinstance(obj, dict):
            if ["zcbor_bstr"] == list(obj.keys()):
                if isinstance(obj["zcbor_bstr"], str):
                    bstr = bytes.fromhex(obj["zcbor_bstr"])
                else:
                    bstr = _dumps(self._from_yaml_obj(obj["zcbor_bstr"], can), canonical=can)
                return bstr
            elif ["zcbor_tag", "zcbor_tag_val"] == list(obj.keys()):
                tag = obj["zcbor_tag"]
                if type(tag) is not int or not 0 <= tag < 2**64:
                    raise ValueError(f"zcbor_tag must be an integer from 0 to 2**64-1, not {tag!r}")
                return CBORTag(tag, self._from_yaml_obj(obj["zcbor_tag_val"], can))
            # ============ Float Precision Support ============
            elif ["zcbor_float16"] == list(obj.keys()):
                return Float16(obj["zcbor_float16"])
            elif ["zcbor_float32"] == list(obj.keys()):
                return Float32(obj["zcbor_float32"])
            elif ["zcbor_float64"] == list(obj.keys()):
                return Float64(obj["zcbor_float64"])
            # =================================================
            retval = dict()
            for key, val in obj.items():
                if isinstance(key, str) and getrp(r"zcbor_keyval\d+").fullmatch(key) is not None:
                    if not isinstance(val, dict) or not {"key", "val"} <= val.keys():
                        raise ValueError(f"{key} must be a map with 'key' and 'val', not {val!r}")
                    new_key = hashable(self._from_yaml_obj(val["key"], can))
                    try:
                        hash(new_key)
                    except (TypeError, RuntimeError) as e:  # CBORTag raises RuntimeError.
                        raise ValueError(f"Unsupported {key} key {val['key']!r}: {e}") from e
                    retval[new_key] = self._from_yaml_obj(val["val"], can)
                else:
                    retval[key] = self._from_yaml_obj(val, can)
            return retval
        return obj

    def _to_yaml_obj(self, obj):
        """inverse of _from_yaml_obj"""
        if isinstance(obj, list) or isinstance(obj, tuple):
            return [self._to_yaml_obj(elem) for elem in obj]
        elif isinstance(obj, (dict, zfrozendict)):
            retval = dict()
            i = 0
            for key, val in obj.items():
                if not isinstance(key, str):
                    retval[f"zcbor_keyval{i}"] = {
                        "key": self._to_yaml_obj(key),
                        "val": self._to_yaml_obj(val),
                    }
                    i += 1
                else:
                    retval[key] = self._to_yaml_obj(val)
            return retval
        elif isinstance(obj, bytes):
            try:
                bstr_obj = self._to_yaml_obj(strict_loads(obj))
            except CBORDecodeError:
                bstr_obj = obj.hex()
            return {"zcbor_bstr": bstr_obj}
        elif isinstance(obj, CBORTag):
            return {"zcbor_tag": obj.tag, "zcbor_tag_val": self._to_yaml_obj(obj.value)}
        elif obj is undefined:
            return ["zcbor_undefined"]
        assert not isinstance(obj, bytes)
        return obj

    def from_yaml(self, yaml_str, yaml_compat=False, canonical=False):
        """YAML str => CBOR bytestr"""
        yaml_obj = yaml_load(yaml_str)
        obj = self._from_yaml_obj(yaml_obj, canonical) if yaml_compat else yaml_obj
        self.validate_obj(obj)
        return _dumps(obj, canonical=canonical)

    def obj_to_yaml(self, obj, yaml_compat=False):
        """CBOR object => YAML str"""
        self.validate_obj(obj)
        yaml_obj = self._to_yaml_obj(obj) if yaml_compat else obj
        return yaml_dump(yaml_obj)

    def str_to_yaml(self, cbor_str, yaml_compat=False):
        """CBOR bytestring => YAML str"""
        return self.obj_to_yaml(loads(cbor_str), yaml_compat=yaml_compat)

    def from_json(self, json_str, yaml_compat=False, canonical=False):
        """JSON str => CBOR bytestr"""
        json_obj = json_load(json_str)
        obj = self._from_yaml_obj(json_obj, canonical) if yaml_compat else json_obj
        self.validate_obj(obj)
        return _dumps(obj, canonical=canonical)

    def obj_to_json(self, obj, yaml_compat=False):
        """CBOR object => JSON str"""
        self.validate_obj(obj)
        json_obj = self._to_yaml_obj(obj) if yaml_compat else obj

        def zfrozendict_to_dict(obj):
            if isinstance(obj, zfrozendict):
                return dict(obj)
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

        return json_dump(json_obj, default=zfrozendict_to_dict)

    def str_to_json(self, cbor_str, yaml_compat=False):
        """CBOR bytestring => JSON str"""
        return self.obj_to_json(loads(cbor_str), yaml_compat=yaml_compat)

    def str_to_c_code(self, cbor_str, var_name, columns=0):
        """CBOR bytestring => C code (uint8_t array initialization)"""
        arr = ", ".join(f"0x{c:02x}" for c in cbor_str)
        if columns:
            arr = "\n" + indent("\n".join(wrap(arr, 6 * columns)), "\t") + "\n"
        return f"uint8_t {var_name}[] = {{{arr}}};\n"

    def str_to_canonical(self, cbor_str):
        """CBOR bytestring => canonical CBOR bytestring."""
        return self.from_yaml(
            self.str_to_yaml(cbor_str, yaml_compat=True), yaml_compat=True, canonical=True
        )


class XcoderTuple(NamedTuple):
    body: list
    func_name: str
    type_name: str


class CddlTypes(NamedTuple):
    my_types: dict
    my_control_groups: dict


class CodeGenerator(CddlXcoder):
    """Class for generating C code that encode/decodes CBOR and validates it according to the CDDL."""

    def __init__(
        self,
        *,
        mode,
        entry_type_names,
        add_defines=False,
        default_bit_size=defaults["default_bit_size"],
        default_max_qty_define="ZCBOR_DEFAULT_MAX_QTY",
        unordered_maps=False,
        **kwargs,
    ):
        super(CodeGenerator, self).__init__(**kwargs)

        # Used as a guard against endless recursion in self.dependsOn()
        self.depends_on_call = False
        self.id_prefix = None
        self.mode = mode
        self.entry_type_names = entry_type_names
        self.add_defines = add_defines
        self.default_bit_size = default_bit_size
        self.default_max_qty_define = default_max_qty_define
        self.unordered_maps = unordered_maps

    @classmethod
    def from_cddl(cddl_class, *, mode, **kwargs):
        cddl_res = super(CodeGenerator, cddl_class).from_cddl(mode=mode, **kwargs)
        for entry in kwargs["entry_type_names"]:
            if entry not in cddl_res.my_types:
                raise cddl_class.unknown_type_error(entry, cddl_res.my_control_groups, "entry type")
        return cddl_res

    def check_code_limits(self):
        """Check that the tags (uint32_t) and integer values (int64_t) fit in the generated code.

        This is done while generating code, so only for the types that code is generated for.
        """
        for tag in self.tags:
            if tag > UINT32_MAX:
                raise CddlParsingError(
                    f"Tag {tag} in {self.get_base_name()} is too large for generated code: "
                    "zcbor only supports tags up to 4294967295 (UINT32_MAX)."
                )
        if self.type in ("INT", "NINT") and self.value is not None and self.value < INT64_MIN:
            raise CddlParsingError(
                f"Integer {self.value} in {self.get_base_name()} is too small for generated code: "
                "zcbor only supports integers down to -9223372036854775808 (INT64_MIN)."
            )
        if self.type == "INT":
            # The value is from .eq. A .default value has type UINT, but is stored in a signed int.
            for val in (self.value, self.default.value if self.default is not None else None):
                if val is not None and val > INT64_MAX:
                    raise CddlParsingError(
                        f"Integer {val} in {self.get_base_name()} is too large for generated code: "
                        "zcbor only supports int values up to 9223372036854775807 (INT64_MAX)."
                    )
        if self.type in ("INT", "UINT", "NINT") and self.value is None:
            self.check_int_range()
        if self.default is not None:
            self.default.check_code_limits()

    def check_int_range(self):
        """Check that the value bounds of this integer allow at least one value of its C type.

        A range without any CBOR value is allowed: it matches nothing, see value_range_is_empty().
        """
        if self.value_range_is_empty():
            return
        c_min, c_max = self.int_bounds(self.c_int_range())
        if c_min > c_max:
            bounds_str = " and ".join(f"{op} {val}" for op, val in filter(None, self.value_bounds()))
            c_type = f"{'u' if self.type == 'UINT' else ''}int{self.bit_size()}_t"
            raise CddlParsingError(
                f"Integer range in {self.get_base_name()} can't be represented in generated code: "
                f"no {c_type} value is {bounds_str}."
            )

    def post_process(self):
        self.set_id_prefix()
        super().post_process()

    def post_process_control_group(self, name):
        self.set_id_prefix()
        super().post_process_control_group(name)

    def id(self, with_prefix=True):
        """Add uniqueness to the base name."""
        raw_name = self.get_base_name()
        if not with_prefix and self.short_names:
            return raw_name
        if (
            self.id_prefix
            and (f"{self.id_prefix}_" not in raw_name)
            and (self.id_prefix != raw_name.strip("_"))
        ):
            return f"{self.id_prefix}_{raw_name}"
        if (
            self.base_stem
            and (f"{self.base_stem}_" not in raw_name)
            and (self.base_stem != raw_name.strip("_"))
        ):
            return f"{self.base_stem}_{raw_name}"
        return raw_name

    def set_id_prefix(self, id_prefix=""):
        self.id_prefix = id_prefix
        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            for child in self.value:
                if child.single_func_impl_condition():
                    child.set_id_prefix(self.generate_base_name())
                else:
                    child.set_id_prefix(self.child_base_id())
        if self.cbor:
            self.cbor.set_id_prefix(self.child_base_id())
        if self.key:
            self.key.set_id_prefix(self.child_base_id())
        if self.default:
            self.default.set_id_prefix(self.child_base_id())

    def child_base_id(self):
        """Id to pass to children for them to use as basis for their id/base name."""
        return self.id()

    def var_func_name(self, with_prefix=False):
        name = self.id(with_prefix=with_prefix)
        if name in c_keywords:
            name = name.capitalize()
        elif name in c_keywords_underscore:
            name = "_" + name
        assert name is not None and name != "None", "No name for %s" % self
        return name

    def var_name(self, with_prefix=False):
        """Name of variables and enum members for this element."""
        if (
            self.type in ["LIST", "MAP", "GROUP"]
            and not self.repeated_multi_var_condition()
            and self.value
        ):
            return self.value[0].var_name(with_prefix=with_prefix)
        return self.var_func_name(with_prefix=with_prefix)

    def access_append_delimiter(self, prefix, delimiter, *suffix):
        """Create an access prefix based on an existing prefix, delimiter and a
        suffix.
        """
        assert prefix is not None, "No access prefix for %s" % self.var_name()
        return delimiter.join((prefix,) + suffix)

    def access_append(self, *suffix):
        """Create an access prefix from this element's prefix, delimiter and a
        provided suffix.
        """
        suffix = list(suffix)
        return self.access_append_delimiter(f"(*{struct_ptr_name(self.mode)})", ".", *suffix)

    def var_access(self):
        """ "Path" to this element's variable."""
        if self.is_unambiguous():
            return "NULL"
        return self.access_append()

    def present_var_name(self):
        """Name of the "present" variable for this element."""
        return "%s_present" % (self.var_name())

    def present_var_access(self):
        """Full "path" of the "present" variable for this element."""
        return self.access_append(self.present_var_name())

    def count_var_name(self):
        """Name of the "count" variable for this element."""
        return "%s_count" % (self.var_name())

    def count_var_access(self):
        """Full "path" of the "count" variable for this element.

        If there is no variable (see count_member_condition()), return the exact count as a
        compound literal instead, e.g. (size_t){2}. zcbor_multi_decode() writes the decoded count
        through its address, and that value is lost. The literal lives until the end of the
        enclosing block.
        """
        if not self.count_member_condition():
            return f"(size_t){{{self.val_define_name_or_lit('QTY')}}}"
        return self.access_append(self.count_var_name())

    def choice_var_name(self):
        """Name of the "choice" variable for this element."""
        return self.var_name() + "_choice"

    def enum_var_name(self):
        """Name of the enum entry for this element."""
        return self.var_name(with_prefix=True) + "_c"

    def enum_var(self, int_val=False, use_val_define=False):
        """Enum entry for this element."""
        if not int_val:
            return self.enum_var_name()
        value = self.int_val(force_literal=not use_val_define)
        value = val_to_str(value) if not use_val_define else value
        assert value is not None, "Programmer error: missing integer enum value."
        return f"{self.enum_var_name()} = {value}"

    def choice_var_access(self):
        """Full "path" of the "choice" variable for this element."""
        return self.access_append(self.choice_var_name())

    def multi_member(self):
        """Whether this type has multiple member variables."""
        return self.multi_var_condition() or self.repeated_multi_var_condition()

    def multi_member_decl(self):
        """Like multi_member(), but only counting things that occupy a member variable.

        This is the variant to use when deciding the shape of the generated types;
        multi_member() decides which xcoder functions are needed.
        """
        return self.multi_var_condition() or self.repeated_multi_member_condition()

    def self_repeated_multi_var_condition(self):
        """Whether this value adds any repeated elements by itself. I.e. excluding
        multiple elements from children.
        """
        return self.key_var_condition() or self.cbor_var_condition() or self.choice_var_condition()

    def multi_val_condition(self):
        """Whether this element's actual value has multiple members."""
        return self.type in ["LIST", "MAP", "GROUP", "UNION"] and (
            len(self.value) > 1 or (len(self.value) == 1 and self.value[0].multi_member_decl())
        )

    def repeated_multi_var_condition(self):
        """Whether any extra variables are to be included for this element for each
        repetition.
        """
        return self.self_repeated_multi_var_condition() or self.multi_val_condition()

    def self_repeated_multi_member_condition(self):
        """Like self_repeated_multi_var_condition(), but only counting things that
        actually occupy a member variable.

        A literal key still needs its own xcoder function, but no storage, so it must
        not on its own cause a struct to be generated.
        """
        return self.key_member_condition() or self.cbor_var_condition() or self.choice_var_condition()

    def repeated_multi_member_condition(self):
        """Whether the repeated part of this element holds more than one member."""
        return self.self_repeated_multi_member_condition() or self.multi_val_condition()

    def range_check_condition(self):
        """Whether this element needs a check (memcmp) for a string value."""
        if self.type == "OTHER":
            return self.my_types[self.value].range_check_condition()
        if self.type not in ["INT", "NINT", "UINT", "FLOAT", "BSTR", "TSTR"]:
            return False
        if self.value is not None:
            return False
        if self.type in ["INT", "NINT", "UINT", "FLOAT"] and self.checked_bounds() != (None, None):
            return True
        if self.type == "UINT" and self.bits:
            return True
        if self.type in ["BSTR", "TSTR"] and (self.min_size is not None or self.max_size is not None):
            return True
        return False

    def type_def_condition(self):
        """Whether this element should have a typedef in the code."""
        if self in self.my_types.values() and self.multi_member_decl() and not self.is_unambiguous():
            return True
        return False

    def repeated_type_def_condition(self):
        """Whether this type needs a typedef for its repeated part."""
        return (
            self.repeated_multi_member_condition()
            and self.multi_var_condition()
            and not self.is_unambiguous_repeated()
        )

    def single_func_impl_condition(self):
        """Whether this element needs its own encoder/decoder function."""
        return (
            False
            or self.reduced_key_var_condition()
            or self.cbor_var_condition()
            or ((self.tags or self.cbor_bstr_condition()) and self in self.my_types.values())
            # References call the type's function, so a quantified type needs one, also
            # when it has no typedef (is_unambiguous()).
            or (self.multi_var_condition() and self in self.my_types.values())
            or self.type_def_condition()
            or (self.type in ["LIST", "MAP"])
            or (self.type == "GROUP" and len(self.value) != 0)
            or (
                self.unordered_maps
                and self.is_key
                and (self.repeated_single_func_impl_condition() or self.range_check_condition())
            )
        )

    def repeated_single_func_impl_condition(self):
        """Whether this element needs its own encoder/decoder function."""
        return (
            self.repeated_type_def_condition()
            or (self.type in ["LIST", "MAP", "GROUP"] and self.multi_member())
            or (
                self.multi_var_condition()
                and (
                    self.self_repeated_multi_var_condition()
                    or self.cbor_bstr_condition()
                    or self.range_check_condition()
                    or bool(self.tags)
                )
            )
        )

    def safe_failable(self):
        """Whether decoding this can only fail without consuming anything, i.e. returning to its
        starting point. If not, an optional element is decoded with zcbor_present_decode() (which
        restores the payload after a failed attempt) instead of inline, and a union restores the state
        (zcbor_union_elem_code()) before trying the next member."""
        if self.count_var_condition():
            # zcbor_multi_decode*() restore the state from before the failing iteration (see
            # multi_decode_w_backup_condition()), but earlier iterations stay consumed.
            return isinstance(self.min_qty, int) and self.min_qty <= 1
        if self.key is not None or self.tags or self.range_check_condition():
            return False
        if self.cbor_bstr_condition() or self.type in ["LIST", "MAP"]:
            return False  # zcbor_*_end_force_decode() keeps the payload where decoding failed.
        if self.type == "GROUP":
            return len(self.value) == 0 or (len(self.value) == 1 and self.value[0].safe_failable())
        if self.type == "UNION":
            # The union restores the state between its members, but not after the last one.
            return not self.implicit_union_condition() and (
                len(self.value) == 0 or self.value[-1].safe_failable()
            )
        if self.type == "OTHER":
            return self.my_types[self.value].safe_failable()
        return True

    def fail_leaves_processed(self):
        """Whether decoding this element in an unordered map can fail after marking one or more
        entries of the map as processed (zcbor_elem_processed()), leaving them marked.

        If a failure is not propagated to the map itself, but caught by a repetition or an
        optional element, the marked entries can then not be found by later members."""
        if not (self.unordered_maps and self.mode == "decode"):
            return False
        if self.multi_var_condition():
            # A failing iteration is undone (multi_decode_w_backup_condition() picks the _w_backup
            # variant when needed). But if fewer than min_qty iterations succeed, the successful
            # ones stay marked, which is only possible when min_qty > 1.
            return not (isinstance(self.min_qty, int) and self.min_qty <= 1) and bool(self.is_in_map())
        return self.repeated_fail_leaves_processed()

    def repeated_fail_leaves_processed(self):
        """Like fail_leaves_processed(), but for a single repetition of this element (without the
        quantifier)."""
        if not (self.unordered_maps and self.mode == "decode"):
            return False
        if self.type == "GROUP":
            # The group leaves entries marked if a member does, or if a member can fail after an
            # earlier member has marked its entry (processed). A member that contains a key
            # (is_in_map()) has marked its entry when it succeeded; an optional one may not have,
            # which is only conservative.
            processed = False
            for child in self.value:
                can_fail = not child.can_be_empty(self.prototype.empty_types)
                if child.fail_leaves_processed() or (processed and can_fail):
                    return True
                processed = processed or bool(child.is_in_map())
            return False
        if self.type == "UNION":
            # The union restores the state before trying the next member (if needed), so only
            # the last member, or a member with no restoring after it, can leave entries marked.
            return any(
                child.fail_leaves_processed()
                and (i == len(self.value) - 1 or not self.union_elem_restore_condition(i + 1))
                for i, child in enumerate(self.value)
            )
        if self.type == "OTHER":
            return self.my_types[self.value].fail_leaves_processed()
        return False

    def int_val(self, force_literal=False):
        """If this element is, or starts with, an integer, return the value or #define name."""
        if self.multi_var_condition():
            # The element can be absent or repeated, so the integer might not be there.
            return None
        elif self.key:
            return self.key.int_val(force_literal=force_literal)
        elif self.tags:
            return None
        elif self.type in ("UINT", "NINT") and self.is_unambiguous():
            return self.value if force_literal else self.val_define_name_or_lit("VAL")
        elif self.type == "GROUP" and len(self.value) > 0:
            return self.value[0].int_val(force_literal=force_literal)
        elif (
            self.type == "OTHER"
            and not self.single_func_impl_condition()
            and not self.my_types[self.value].single_func_impl_condition()
        ):
            return self.my_types[self.value].int_val(force_literal=force_literal)
        return None

    def is_int_disambiguated(self):
        """Whether this element starts with a specific integer that can be used to immediately
        disambiguate it from other elements.
        """
        return self.int_val(force_literal=True) is not None

    def all_children_disambiguated(self, min_val, max_val):
        """Whether all children of this element can be disambiguated via a starting integer.

        This is relevant because it allows the decoder to directly decode the integer into an enum
        value.
        The min_val and max_val are to check whether the integers are within a certain range.
        """
        values = set(child.int_val(force_literal=True) for child in self.value)
        retval = (
            (len(values) == len(self.value))
            and None not in values
            and max(values) <= max_val
            and min(values) >= min_val
        )
        return retval

    def all_children_int_disambiguated(self):
        """See all_children_disambiguated()"""
        return self.all_children_disambiguated(INT32_MIN, INT32_MAX)

    def all_children_uint_disambiguated(self):
        """See all_children_disambiguated()"""
        return self.all_children_disambiguated(0, INT32_MAX)

    def is_entry_type(self):
        """Whether this element (an OTHER) refers to an entry type, directly or via aliases.

        A modifier (e.g. a tag) on this element or on an alias means it's not exactly the entry
        type. A quantifier is allowed, since it only repeats the entry type."""
        return (
            (self.type == "OTHER")
            and (self.modifiers.keys() <= {"value", "quantifier"})
            and (self.value in self.entry_type_names or self.my_types[self.value].is_entry_type())
        )

    def is_cbor(self):
        """Whether to include a "cbor" variable for this element.

        For a reference to another type, full_type_name() also includes the reference's own count
        or "present" member, which is needed even when the referenced type stores nothing (e.g.
        nil)."""
        return self.full_type_name() is not None

    def cbor_var_condition(self):
        """Whether to include a "cbor" variable for this element.

        Not when the contents are an entry type, since they are not encoded/decoded. That is only
        checked here, at the top of the contents: an entry type deeper down, e.g. behind a tag, is
        encoded/decoded into the variable."""
        return self.cbor_bstr_condition() and self.cbor.is_cbor()

    def init_kwargs(self):
        """Override the init_kwargs() function."""
        return {
            **(super().init_kwargs()),
            "mode": self.mode,
            "entry_type_names": self.entry_type_names,
            "add_defines": self.add_defines,
            "default_bit_size": self.default_bit_size,
            "default_max_qty_define": self.default_max_qty_define,
            "unordered_maps": self.unordered_maps,
        }

    def present_var(self):
        """Declaration of the "present" variable for this element."""
        return ["bool %s;" % self.present_var_name()]

    def count_var(self):
        """Declaration of the "count" variable for this element."""
        return ["size_t %s;" % self.count_var_name()]

    def anonymous_choice_var(self, use_val_defines=False):
        """Declaration of the "choice" variable for this element."""
        int_vals = self.all_children_int_disambiguated()
        return self.enclose(
            "enum",
            [val.enum_var(int_vals, use_val_define=use_val_defines) + "," for val in self.value],
        )

    def choice_var(self):
        """Declaration of the "choice" variable for this element."""
        var = self.anonymous_choice_var(use_val_defines=True)
        var[-1] += f" {self.choice_var_name()};"
        return var

    def child_declarations(self):
        """Declaration of the variables of all children."""
        decl = [line for child in self.value for line in child.full_declaration()]
        return decl

    def raw_type_name(self):
        """Base name if this element needs to declare a type."""
        return "struct %s" % self.var_func_name(with_prefix=True)

    def enum_type_name(self):
        return "enum %s" % self.var_func_name(with_prefix=True)

    def bit_size(self):
        """The bit width of the integers as represented in code."""
        if self.type in ["UINT", "INT", "NINT"]:
            default = self.default_bit_size
            assert default in [8, 16, 32, 64], f"Invalid default bit size: {default}."
            default_max = INT_MAX[default]  # This doesn't need to be exact, hence no UINT_MAX
            default_min = 0 if self.type == "UINT" else INT_MIN[default]

            candidates = []
            # Fixed values can be emitted as editable #defines, so use at least 32 bits.
            if self.type in ["UINT", "NINT"] and self.value is not None:
                candidates.append(32)

            # Inclusive bounds, so e.g. uint .gt 0xffffffff gets 64 bits, and uint .lt 256 gets 8.
            lowest, highest = self.int_bounds()
            lowest = default_min if lowest is None else lowest
            highest = default_max if highest is None else highest
            values = [self.value or 0, highest, lowest]
            if self.default is not None:
                # The default value is assigned to the same variable, so it must fit.
                values.append(self.default.value)

            for v in values:
                if self.type == "UINT":
                    if v > UINT32_MAX:
                        bit_size = 64
                    elif v > UINT16_MAX:
                        bit_size = 32
                    elif v > UINT8_MAX:
                        bit_size = 16
                    else:
                        bit_size = 8
                else:
                    if (v > INT32_MAX) or (v < INT32_MIN):
                        bit_size = 64
                    elif (v > INT16_MAX) or (v < INT16_MIN):
                        bit_size = 32
                    elif (v > INT8_MAX) or (v < INT8_MIN):
                        bit_size = 16
                    else:
                        bit_size = 8
                candidates.append(bit_size)

            return max(candidates)
        else:
            return None

    def float_type(self):
        """If this is a floating point number, return the C type to use for it."""
        if self.type != "FLOAT":
            return None

        max_size = self.max_size or 8

        if max_size <= 4:
            return "float"
        elif max_size == 8:
            return "double"
        else:
            raise ValueError("Floats must have 2, 4 or 8 bytes of precision.")

    def val_type_name(self):
        """Name of the type of this element's actual value variable."""
        if self.multi_val_condition():
            return self.raw_type_name()

        # Will fail runtime if we don't use lambda for type_name()
        # pylint: disable=unnecessary-lambda
        name = {
            "INT": lambda: f"int{self.bit_size()}_t",
            "UINT": lambda: f"uint{self.bit_size()}_t",
            "NINT": lambda: f"int{self.bit_size()}_t",
            "FLOAT": lambda: self.float_type(),
            "BSTR": lambda: "struct zcbor_string",
            "TSTR": lambda: "struct zcbor_string",
            "BOOL": lambda: "bool",
            "NIL": lambda: None,
            "UNDEF": lambda: None,
            "ANY": lambda: None,
            "LIST": lambda: self.value[0].full_type_name() if len(self.value) >= 1 else None,
            "MAP": lambda: self.value[0].full_type_name() if len(self.value) >= 1 else None,
            "GROUP": lambda: self.value[0].full_type_name() if len(self.value) >= 1 else None,
            "OTHER": lambda: self.my_types[self.value].full_type_name(),
        }[self.type]()

        return name

    def repeated_type_name(self):
        """Name of the type for the repeated part of this element.

        I.e. the part that happens multiple times if the element has a quantifier.
        not including things like the "count" or "present" variable.
        """
        if self.repeated_type_def_condition():
            return self.raw_type_name() + "_r"
        if self.self_repeated_multi_member_condition():
            return self.raw_type_name()
        return self.val_type_name()

    def full_type_name(self):
        """Name of the type for this element."""
        if self.multi_var_condition():
            name = self.raw_type_name()
        else:
            name = self.repeated_type_name()
        return name

    def construct_declaration(self, var_type, full=False, anonymous=False):
        """Take a multi member type name and create a variable declaration.

        Make it an array if the element is repeated.
        """
        if var_type:
            assert var_type[-1][-1] == "}" or len(var_type) == 1, f"Expected single var: {var_type!r}"
            if not anonymous or var_type[-1][-1] != "}":
                var_name = self.var_name()
                equal = self.min_qty == self.max_qty and self.min_qty is not None
                max_qty = self.val_define_name_or_lit("MAX_QTY" if not equal else "QTY")
                var_type[-1] += f' {var_name}{f"[{max_qty}]" if full and self.max_qty != 1 else ""}'
            var_type = add_semicolon(var_type)
        return var_type

    def var_type(self):
        """The type for this element as a member variable."""
        if not self.multi_val_condition() and self.val_type_name() is not None:
            return [self.val_type_name()]
        elif self.type == "UNION":
            return self.union_type()
        return []

    def enclose(self, ingress, declaration):
        """Enclose a list of declarations in a block (struct, union or enum)."""
        if declaration:
            return [f"{ingress} {{"] + [indentation + line for line in declaration] + ["}"]
        else:
            return []

    def union_type(self):
        """Type declaration for unions."""
        cdecl = list()
        for child in self.value:
            if not child.is_unambiguous():
                cdecl.extend(child.construct_declaration(child.single_var_type(), anonymous=True))
        return self.enclose("union", cdecl)

    def repeated_declaration(self):
        """Declaration of the repeated part of this element."""
        if self.is_unambiguous_repeated():
            return []

        if self.type in ["LIST", "MAP", "GROUP"]:
            decl = self.child_declarations()
        else:
            decl = self.construct_declaration(self.var_type(), anonymous=(self.type == "UNION"))

        if self.reduced_key_var_condition():
            key_var = self.key.full_declaration()
            decl = key_var + decl

        if self.choice_var_condition():
            choice_var = self.choice_var()
            decl += choice_var

        if self.cbor_var_condition():
            cbor_var = self.cbor.full_declaration()
            decl += cbor_var

        return decl

    def full_declaration(self):
        """Declaration of the full type for this element."""

        if self.is_unambiguous():
            return []

        if self.multi_var_condition():
            if self.is_unambiguous_repeated():
                decl = []
            else:
                type_name = self.repeated_type_name()
                decl = self.construct_declaration(
                    [type_name] if type_name is not None else [],
                    full=True,
                )
        else:
            decl = self.repeated_declaration()

        if self.count_var_condition():
            count_var = self.count_var()
            decl += count_var

        if self.present_var_condition():
            present_var = self.present_var()
            decl += present_var

        return decl

    def single_var_type(self, full=True):
        """Return the type definition of this element.

        If there are multiple variables, wrap them in a
        struct so the function always returns a single type with no name. If full is False, only
        repeated part is used.
        """
        if full and self.multi_member_decl():
            return self.enclose_struct(self.full_declaration())
        elif not full and self.repeated_multi_member_condition():
            return self.enclose_struct(self.repeated_declaration())
        else:
            return self.var_type()

    def enclose_struct(self, declaration):
        """Enclose declarations in a struct, and check that the member names are unique."""
        names = [m[1] for line in declaration if (m := getrp(r"(\w+)(\[\w+\])?;$").search(line))]
        duplicates = sorted(set(name for name in names if names.count(name) > 1))
        if duplicates:
            raise CddlParsingError(
                f"Two elements get the same C struct member name {', '.join(duplicates)}.\n"
                "Names come from labels, keys, values, or type names (with '-' replaced by '_').\n"
                "Make the names distinct, e.g. by adding or changing labels ([a: uint, b: uint])."
            )
        return self.enclose("struct", declaration)

    def type_def(self):
        """Return the type definition of this element, and all its children + key + cbor."""
        ret_val = []
        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            ret_val.extend(
                [elem for typedef in [child.type_def() for child in self.value] for elem in typedef]
            )
        if self.bits:
            ret_val.extend(self.my_control_groups[self.bits.value].type_def_bits())
        if self.cbor_var_condition():
            ret_val.extend(self.cbor.type_def())
        if self.reduced_key_var_condition():
            ret_val.extend(self.key.type_def())
        if self.type == "OTHER":
            ret_val.extend(self.my_types[self.value].type_def())
        if self.repeated_type_def_condition():
            type_def_list = self.single_var_type(full=False)
            if type_def_list:
                ret_val.extend([(type_def_list, self.repeated_type_name())])
        if self.type_def_condition():
            type_def_list = self.single_var_type()
            if type_def_list:
                ret_val.extend([(type_def_list, self.full_type_name())])
        return ret_val

    def type_def_bits(self):
        tdef = self.anonymous_choice_var()
        return [(tdef, self.enum_type_name())]

    def float_prefix(self):
        if self.type != "FLOAT":
            return ""

        min_size = self.min_size or 2
        max_size = self.max_size or 8

        if max_size == 2:
            return "float16"
        elif min_size == 2 and max_size == 4:
            return "float16_32" if self.mode == "decode" else "float32"
        if min_size == 4 and max_size == 4:
            return "float32"
        elif min_size == 4 and max_size == 8:
            return "float32_64" if self.mode == "decode" else "float64"
        elif min_size == 8 and max_size == 8:
            return "float64"
        elif min_size <= 4 and max_size == 8:
            return "float" if self.mode == "decode" else "float64"
        else:
            raise ValueError("Floats must have 2, 4 or 8 bytes of precision.")

    def single_func_prim_prefix(self):
        if self.type == "OTHER":
            return self.my_types[self.value].single_func_prim_prefix()
        return {
            "INT": f"zcbor_int{self.bit_size()}",
            "UINT": f"zcbor_uint{self.bit_size()}",
            "NINT": f"zcbor_int{self.bit_size()}",
            "FLOAT": f"zcbor_{self.float_prefix()}",
            "BSTR": f"zcbor_bstr",
            "TSTR": f"zcbor_tstr",
            "BOOL": f"zcbor_bool",
            "NIL": f"zcbor_nil",
            "UNDEF": f"zcbor_undefined",
            "ANY": f"zcbor_any",
        }[self.type]

    def xcode_func_name(self):
        """Name of the encoder/decoder function for this element."""
        return f"{self.mode}_{self.var_func_name(with_prefix=True)}"

    def repeated_xcode_func_name(self):
        """Name of the encoder/decoder function for the repeated part of this element."""
        return f"{self.mode}_repeated_{self.var_func_name(with_prefix=True)}"

    def single_func_prim_name(self, union_int=None, ptr_result=False):
        """Function name for xcoding this type, when it is a primitive type"""
        ptr_variant = ptr_result and self.type in ["UINT", "INT", "NINT", "FLOAT", "BOOL"]
        func_prefix = self.single_func_prim_prefix()
        union_action = (union_int or {}).get("action")
        if self.type == "ANY":
            warnings.warn(
                f"{self.var_func_name(with_prefix=True)}: any is not fully supported in generated code. "
                "Decoding skips it, encoding writes nil, and the struct has no member for it.",
                CddlWarning,
            )
        if self.mode == "decode":
            if self.type == "ANY":
                func = "zcbor_any_skip"
            elif not self.is_unambiguous_value():
                func = f"{func_prefix}_decode"
            elif not union_action:
                func = f"{func_prefix}_{'pexpect' if ptr_variant else 'expect'}"
            elif union_action == "EXPECT":
                assert not ptr_variant, "Programmer error: invalid use of expect_union."
                func = f"{func_prefix}_expect_union"
            elif union_action == "DROP":
                return None
        else:
            if self.type == "ANY":
                func = "zcbor_nil_put"
            elif (not self.is_unambiguous_value()) or self.type in ["TSTR", "BSTR"] or ptr_variant:
                func = f"{func_prefix}_encode"
            else:
                func = f"{func_prefix}_put"
        return func

    def single_func_prim(self, *, res_var, access, union_int=None, ptr_result=False):
        """Return the function name and arguments to call to encode/decode this element.

        Only used when this element DOESN'T define its own encoder/decoder function (when it's a
        primitive type, for which functions already exist, or when the function is defined elsewhere
        ("OTHER"))
        """
        assert self.type not in ["LIST", "MAP"], "Must have wrapper function for list or map."

        if self.type == "GROUP":
            assert len(self.value) == 0, "Group should have no children to get here."
            return (None, None)

        if self.type == "OTHER":
            return self.my_types[self.value].single_func(
                res_var=res_var,
                access=access,
                union_int=union_int,
                ptr_result=ptr_result,
            )

        func_name = self.single_func_prim_name(union_int, ptr_result=ptr_result)
        if func_name is None:
            return (None, None)

        if self.type in ["NIL", "UNDEF", "ANY"]:
            arg = "NULL"
        elif not self.is_unambiguous_value():
            arg = deref_if_not_null(access)
        elif self.type in ["BSTR", "TSTR"]:
            arg = assign_tmp_str(self.val_define_name_or_lit("VAL"))
        elif self.type in ["UINT", "INT", "NINT", "FLOAT", "BOOL"]:
            value = (union_int or {}).get("enum") or self.val_define_name_or_lit("VAL")
            arg = f"&({self.val_type_name()}){{{value}}}" if ptr_result else value
        else:
            assert False, "Should not come here."

        return (func_name, arg)

    def single_func(self, *, res_var, access=None, union_int=None, ptr_result=False):
        """Return the function name and arguments to call to encode/decode this element."""
        if self.single_func_impl_condition():
            return (self.xcode_func_name(), deref_if_not_null(access or self.var_access()))
        else:
            return self.single_func_prim(
                res_var=res_var,
                access=access or self.full_val_access(res_var=res_var),
                union_int=union_int,
                ptr_result=ptr_result,
            )

    def repeated_single_func(self, *, res_var, ptr_result=False):
        """Return the function name and arguments to call to encode/decode the repeated
        part of this element.
        """
        val_access = self.repeated_val_access(res_var=res_var)
        if self.repeated_single_func_impl_condition():
            return (self.repeated_xcode_func_name(), deref_if_not_null(val_access))
        else:
            return self.single_func_prim(res_var=res_var, access=val_access, ptr_result=ptr_result)

    def cbor_bstr_condition(self):
        """Whether this element is a bstr whose contents are encoded/decoded as CBOR, using
        zcbor_bstr_start_*() and zcbor_bstr_end_*().

        Unlike cbor_var_condition(), this is also true when the contents have no variable in the
        struct, e.g. "bstr .cbor any"."""
        return (self.cbor is not None) and not self.cbor.is_entry_type()

    def num_backups_self(self):
        return (
            int(self.cbor_bstr_condition())
            + int(self.type in ["LIST", "MAP", "UNION"])
            + int(self.multi_decode_w_backup_condition())
        )

    def num_backups(self):
        """Calculate the number of state var backups needed for this element and all descendants."""
        total = 0
        if self.key:
            total += self.key.num_backups()
        if self.cbor_bstr_condition():
            total += self.cbor.num_backups()
        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            total += max([child.num_backups() for child in self.value] + [0])
        if self.type == "OTHER":
            total += self.my_types[self.value].num_backups()
        total += self.num_backups_self()
        return total

    def _num_map_search_flags(self, is_in_map=False):
        """Calculate the number of map search flags needed for this element and all descendants.

        When maps are nested, they all need flags at the same time, so this functions finds the
        "longest path", i.e. which combination of nestings needs the highest number of flags.

        Some of the calculations are returned as strings representing C expressions, since they
        might involve C macros, e.g. *_DEFAULT_MAX_QTY."""

        def s_filter(it):
            return filter(lambda x: x not in ("", "0"), it)

        def s_sum(it):
            filtered_it = list(s_filter(it))
            if all(x.isdigit() for x in filtered_it):
                return str(sum(int(x) for x in filtered_it))
            return " + ".join(filtered_it)

        def s_max(it):
            filtered_it = list(s_filter(it))
            if len(filtered_it) == 0:
                return ""
            elif len(filtered_it) == 1:
                return str(filtered_it[0])
            elif all(x.isdigit() for x in filtered_it):
                return str(max(int(x) for x in filtered_it))
            else:
                return f"MAX({filtered_it[0]}, {s_max(filtered_it[1:])})"

        def s_mult(it):
            list_it = list(it)
            if len(list_it) == 0 or any(x in ("", "0") for x in list_it):
                return ""
            filtered_it = [f"{x}" if "+" in x else x for x in filter(lambda x: x.strip("()") != "1", it)]
            if all(x.isdigit() for x in filtered_it):
                return str(prod(int(x) for x in filtered_it))
            return " * ".join(filtered_it) if filtered_it else "1"

        def s_round_bits_to_nearest_byte(bits_str):
            if bits_str in ("", "0"):
                return ""
            elif bits_str.isdigit():
                return str(divide_round_up(int(bits_str), 8) * 8)
            else:
                return f"ZCBOR_ROUND_UP({bits_str}, 8)"

        total_this = ""  # Number of flags needed for the current map
        total_nested = ""  # Number of flags needed for nested maps
        total_multi_decode = 0  # Number of times multi_decode is used in the map
        total_unions = 0  # Number of nested unions within the map

        if self.multi_decode_w_backup_condition():
            total_multi_decode += 1
        if self.key:
            flags, nested_flags, _, __ = self.key._num_map_search_flags(is_in_map=is_in_map)
            assert flags == "", "keys cannot have keys"
            total_nested = s_sum((total_nested, nested_flags))
            total_this = s_sum((total_this, "1"))
        if self.cbor_bstr_condition():
            flags, nested_flags, _, __ = self.cbor._num_map_search_flags(is_in_map=False)
            assert flags == "", "Cannot have bare keys directly within .cbor."
            total_nested = s_sum((total_nested, nested_flags))
        # Empty containers (e.g. "{}") have no children, so they need no flags.
        if self.type in ["LIST", "MAP", "GROUP", "UNION"] and len(self.value) != 0:
            c_is_in_map = {"LIST": False, "MAP": True, "GROUP": is_in_map, "UNION": is_in_map}[self.type]
            c_flags, c_nested_flags, c_total_multi_decode, c_total_unions = zip(
                *(child._num_map_search_flags(is_in_map=c_is_in_map) for child in self.value)
            )
            total_nested = s_max([total_nested] + list(c_nested_flags))
            if self.type == "MAP":
                # Round up to the nearest byte because only whole bytes worth of flags can be
                # reserved per map.
                # Also, this is where the flag count is moved from "this" map to a "nested" map.
                c_flags_rounded = s_round_bits_to_nearest_byte(s_sum(c_flags))
                if c_flags_rounded not in ("", "0"):
                    if self.unordered_maps:
                        multiplier = 1 + max(c_total_multi_decode) + max(c_total_unions)
                        mult_flags = s_mult((c_flags_rounded, str(multiplier)))
                        total_nested = s_sum((total_nested, mult_flags))
                    else:
                        total_nested = s_sum((total_nested, c_flags_rounded))
            elif self.type == "LIST":
                assert not any(c_flags), "Cannot have keys in LIST"
            elif self.type == "GROUP":
                total_this = s_sum([total_this] + list(c_flags))
                total_multi_decode += max(c_total_multi_decode)
                total_unions += max(c_total_unions)
            elif self.type == "UNION":
                # Take the max since only one member of a union will be found at one time.
                total_this = s_sum((total_this, s_max(c_flags)))
                total_multi_decode += max(c_total_multi_decode)
                total_unions += max(c_total_unions)
                if not self.implicit_union_condition():
                    total_unions += 1

        if self.type == "OTHER":
            search_flags_out = self.my_types[self.value]._num_map_search_flags(is_in_map=is_in_map)
            flags, nested_flags, multi_decode, unions = search_flags_out
            total_this = s_sum((total_this, flags))
            total_nested = s_sum((total_nested, nested_flags))
            total_multi_decode += multi_decode
            total_unions += unions

        total_this_out = ""
        equal = self.min_qty == self.max_qty and self.min_qty is not None
        qty_expr = self.val_define_name_or_lit("MAX_QTY" if not equal else "QTY")
        max_qty = "1" if self.max_qty == 1 else str(qty_expr)
        if total_this not in ("", "0"):
            total_this_out = s_mult((total_this, max_qty))
        else:
            total_this_out = ""

        if total_nested not in ("", "0"):
            if total_nested.isdigit():
                total_nested_out = total_nested
            else:
                total_nested_out = f"({total_nested})"
        else:
            total_nested_out = ""

        # Only the total_this is affected by repetitions, because the nested flags are freed and
        # allocated for each repetition.
        return total_this_out, total_nested_out, total_multi_decode, total_unions

    def num_map_search_flags(self):
        """Calculate the number of map search flags needed with this element as root.

        Discard all but the nested flags, assuming there are no flags used before we are in a map.
        """

        return self._num_map_search_flags()[1]

    def depends_on(self):
        """Return a number indicating how many other elements this element depends on.

        Used for putting functions and typedefs in the right order.
        """
        ret_vals = [1]

        if not self.depends_on_call:
            self.depends_on_call = True
            if self.cbor_var_condition():
                ret_vals.append(self.cbor.depends_on())
            if self.key:
                ret_vals.append(self.key.depends_on())
            if self.type == "OTHER":
                ret_vals.append(1 + self.my_types[self.value].depends_on())
            if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
                ret_vals.extend(child.depends_on() for child in self.value)
            self.depends_on_call = False

        return max(ret_vals)

    def xcode_single_func_prim(self, *, res_var, union_int=None):
        """Make a string from the list returned by single_func_prim()"""
        val_access = self.val_access(res_var=res_var)
        return xcode_statement(
            *self.single_func_prim(res_var=res_var, access=val_access, union_int=union_int)
        )

    def list_counts(self):
        """Recursively sum the total minimum and maximum element count for this element."""

        retval = {
            "INT": lambda: (self.min_qty, self.max_qty),
            "UINT": lambda: (self.min_qty, self.max_qty),
            "NINT": lambda: (self.min_qty, self.max_qty),
            "FLOAT": lambda: (self.min_qty, self.max_qty),
            "BSTR": lambda: (self.min_qty, self.max_qty),
            "TSTR": lambda: (self.min_qty, self.max_qty),
            "BOOL": lambda: (self.min_qty, self.max_qty),
            "NIL": lambda: (self.min_qty, self.max_qty),
            "UNDEF": lambda: (self.min_qty, self.max_qty),
            "ANY": lambda: (self.min_qty, self.max_qty),
            # Lists are their own element
            "LIST": lambda: (self.min_qty, self.max_qty),
            # Maps are their own element
            "MAP": lambda: (self.min_qty, self.max_qty),
            "GROUP": lambda: (
                mult_or_none((self.min_qty, sum_or_none((c.list_counts()[0] for c in self.value)))),
                mult_or_none((self.max_qty, sum_or_none((c.list_counts()[1] for c in self.value)))),
            ),
            "UNION": lambda: (
                mult_or_none((self.min_qty, min_or_none((c.list_counts()[0] for c in self.value)))),
                mult_or_none((self.max_qty, max_or_none((c.list_counts()[1] for c in self.value)))),
            ),
            "OTHER": lambda: (
                mult_or_none((self.min_qty, self.my_types[self.value].list_counts()[0])),
                mult_or_none((self.max_qty, self.my_types[self.value].list_counts()[1])),
            ),
        }[self.type]()
        return retval

    def max_child_list_counts(self):
        _, max_counts = (
            zip(*(child.list_counts() for child in self.value)) if self.value else ((0,), (0,))
        )
        return sum_or_none(max_counts, default=0)

    def is_multiple_elem_group(self):
        """Recursively determine whether the current element is a GROUP with multiple elements."""
        if self.type == "UNION":
            return any(child.is_multiple_elem_group() for child in self.value)
        elif self.type == "GROUP":
            if (len(self.value) > 1) and (self.max_qty != self.min_qty):
                return True
        elif self.type == "OTHER":
            if self.my_types[self.value].list_counts() != (1, 1) and (self.max_qty != self.min_qty):
                return True
            return self.my_types[self.value].is_multiple_elem_group()
        return False

    def elem_needs_map_smart_search(self, is_in_map):
        """Recursively determine whether the current element needs ZCBOR_MAP_SMART_SEARCH defined"""
        if (
            is_in_map
            and self.unordered_maps
            and (
                (self.max_qty is None)
                or (self.max_qty > 1)
                or (self.key and not self.key.is_unambiguous_repeated())
            )
        ):
            return True

        if (
            self.type == "OTHER"
            and (self.value not in self.entry_type_names or is_in_map)
            and self.my_types[self.value].elem_needs_map_smart_search(is_in_map)
        ):
            return True

        # Validation of child elements.
        if self.type in ["MAP", "LIST", "UNION", "GROUP"]:
            for child in self.value:
                if child.elem_needs_map_smart_search(
                    self.type != "LIST" and (is_in_map or self.type == "MAP")
                ):
                    return True
        if self.cbor:
            if self.cbor.elem_needs_map_smart_search(False):
                return True

    def xcode_list(self, *, res_var):
        """Return the full code needed to encode/decode a "LIST" or "MAP" element with children."""
        start_func = f"zcbor_{self.type.lower()}_start_{self.mode}"
        end_func = f"zcbor_{self.type.lower()}_end_{self.mode}"
        end_func_force = f"zcbor_list_map_end_force_{self.mode}"

        if self.type == "MAP" and self.mode == "decode" and self.unordered_maps:
            start_func = "zcbor_unordered_map_start_decode"
            end_func = "zcbor_unordered_map_end_decode"
        assert start_func in [
            "zcbor_list_start_decode",
            "zcbor_list_start_encode",
            "zcbor_map_start_decode",
            "zcbor_map_start_encode",
            "zcbor_unordered_map_start_decode",
        ]
        assert end_func in [
            "zcbor_list_end_decode",
            "zcbor_list_end_encode",
            "zcbor_map_end_decode",
            "zcbor_map_end_encode",
            "zcbor_unordered_map_end_decode",
        ]
        assert self.type in ["LIST", "MAP"], "Expected LIST or MAP type, was %s." % self.type
        child_xcode = [c.full_xcode(res_var=res_var) for c in self.value]
        count_arg = f", {self.val_define_name_or_lit('MAX_COUNT')}" if self.mode == "encode" else ""
        return "(%s && ((%s) || (%s, false)))" % (
            f"{start_func}(state{count_arg})",
            f"{newl_ind}&& ".join(child_xcode + [f"{end_func}(state{count_arg})"]),
            f"{end_func_force}(state)",
        )

    def xcode_group(self, *, res_var, union_int=None):
        """Return the full code needed to encode/decode a "GROUP" element's children."""
        assert self.type in ["GROUP"], "Expected GROUP type."

        # Pass union_int to the first child only.
        return "(%s)" % (newl_ind + "&& ").join(
            [self.value[0].full_xcode(res_var=res_var, union_int=union_int)]
            + [child.full_xcode(res_var=res_var) for child in self.value[1:]]
        )

    def is_in_map(self):
        """Return whether this element is in a map (i.e. elements need keys)."""
        if self.key:
            return True
        if self.type in ["LIST", "MAP"]:
            return False
        if self.type in ["GROUP", "UNION"]:
            return any(child.is_in_map() for child in self.value)
        if self.type == "OTHER":
            return self.my_types[self.value].is_in_map()

    def expect_union_condition(self):
        """Whether this UNION element can be decoded without union_start/union_end functions.

        Union optimization is disabled in unordered maps because unpredictable key ordering
        means we cannot know that any current element is part of the union.
        """
        return self.is_int_disambiguated() and not (self.unordered_maps and self.is_in_map())

    def implicit_union_condition(self):
        """Whether this element is a UNION that can be encoded/decoded without union_start/union_end functions."""
        return self.all_children_int_disambiguated() and not (self.unordered_maps and self.is_in_map())

    def union_elem_restore_condition(self, i):
        """Whether this UNION restores the state (zcbor_union_elem_code()) before trying the
        member at index i (i > 0) when decoding. Implicit unions never do."""
        return (
            not self.implicit_union_condition()
            and not self.value[i].expect_union_condition()
            and not self.value[i - 1].safe_failable()
        )

    def xcode_union(self, *, res_var):
        """Return the full code needed to encode/decode a "UNION" element's children."""
        assert self.type in ["UNION"], "Expected UNION type."
        if self.mode == "decode":
            if self.implicit_union_condition():
                lines = []
                lines.extend(
                    [
                        "((%s == %s) && (%s))"
                        % (
                            self.choice_var_access(),
                            child.enum_var_name(),
                            child.full_xcode(res_var=res_var, union_int={"action": "DROP"}),
                        )
                        for child in self.value
                    ]
                )
                func = (
                    f"zcbor_uint_{self.mode}"
                    if self.all_children_uint_disambiguated()
                    else f"zcbor_int_{self.mode}"
                )
                return "((%s) && (%s))" % (
                    f"({func}(state, &{self.choice_var_access()}, "
                    + f"sizeof({self.choice_var_access()})))",
                    "(("
                    + f"{newl_ind}|| ".join(lines)
                    + ") || (zcbor_error(state, ZCBOR_ERR_WRONG_VALUE), false))",
                )

            child_values = []
            for child in self.value:
                union_int = {"action": "EXPECT"} if child.expect_union_condition() else None
                xcode = child.full_xcode(res_var=res_var, union_int=union_int)
                op = comma_operator(f"({self.choice_var_access()} = {child.enum_var_name()})", "true")
                child_values.append(f"({xcode} && {op})")

            # Reset state for all but the first child, if the previous child might have consumed
            # data before failing.
            for i in range(1, len(child_values)):
                if self.union_elem_restore_condition(i):
                    child_values[i] = f"(zcbor_union_elem_code(state) && {child_values[i]})"

            child_code = f"{newl_ind}|| ".join(child_values)
            if len(self.value) > 0:
                return (
                    f"(zcbor_union_start_code(state) "
                    + f"&& (int_res = ({child_code}), zcbor_union_end_code(state), int_res))"
                )
            else:
                return f"({child_code})"
        else:
            # The decoder compares the integers with the enum values, so encode those.
            implicit = self.implicit_union_condition()
            union_int = lambda child: {"enum": child.enum_var_name()} if implicit else None
            return ternary_if_chain(
                self.choice_var_access(),
                [child.enum_var_name() for child in self.value],
                [child.full_xcode(res_var=res_var, union_int=union_int(child)) for child in self.value],
            )

    def xcode_bstr(self, *, res_var):
        if self.cbor_bstr_condition():
            val_access = self.val_access(res_var=res_var)
            access_arg = f", {deref_if_not_null(val_access)}" if self.mode == "decode" else ""
            res_arg = f", &tmp_str" if self.mode == "encode" else ""
            start = f"(zcbor_bstr_start_{self.mode}(state{access_arg}))"
            end = f"(zcbor_bstr_end_{self.mode}(state{res_arg}))"
            end_func_force = f"zcbor_bstr_end_force_{self.mode}(state)"
            body = f"({self.cbor.full_xcode(res_var=res_var)})"
            # The zcbor_bstr_end_*() functions keep the backup when they fail, so end_func_force
            # must also be called when end fails.
            xcode_cbor = f"({start} && (({body} && {end}) || ({end_func_force}, false)))"
            if self.mode == "decode" or self.is_unambiguous():
                return xcode_cbor
            else:
                return (
                    f"({val_access}.value ? (memcpy(&tmp_str, &{val_access}, sizeof(tmp_str)), "
                    f"{self.xcode_single_func_prim(res_var=res_var)}) : ({xcode_cbor}))"
                )
        return self.xcode_single_func_prim(res_var=res_var)

    def xcode_tags(self, *, res_var):
        fn = f"zcbor_tag_{'put' if (self.mode == 'encode') else 'expect'}"
        return [f"{fn}(state, {self.val_define_name_or_lit('TAG', i)})" for i in range(len(self.tags))]

    def value_suffix(self, value_str, float_suffix=True):
        """Appends ULL or LL if a value exceeding 32-bits is used, or f for float literals.

        float_suffix: Whether float literals of float (not double) types get the f suffix."""
        if self.type in ["INT", "NINT", "UINT"]:
            if is_int(value_str) and self.bit_size() == 64:
                return "ULL" if self.type == "UINT" else "LL"
        elif self.type == "FLOAT":
            suffix = "f" if float_suffix and self.float_type() == "float" else ""
            if is_int(value_str):  # E.g. float .le 5
                # Make it floating point, since C converts an integer literal to the float type, and
                # integer literals can't be below INT64_MIN.
                return ".0" + suffix
            if is_float(value_str):
                return suffix
        return ""

    def val_to_lit(self, value, float_suffix=True):
        """Convert value to a C literal, with the appropriate suffix for numbers.

        For strings, value must be the resolved string, i.e. without escape sequences."""
        if self.type in ["TSTR", "BSTR"]:
            return c_str_literal(value)
        # Not e.g. INT32_MAX in float types, since C converts it to the float type.
        value_str = str(value) if self.type == "FLOAT" else val_to_str(value)
        return f"{value_str}{self.value_suffix(value_str, float_suffix)}"

    defines = {
        # Float bounds are double literals (no f suffix), so the C checks compare with the same
        # values as zcbor's Python validation.
        "MIN_VAL": lambda m_self: m_self.val_to_lit(m_self.checked_bounds().lower.value, False),
        "MAX_VAL": lambda m_self: m_self.val_to_lit(m_self.checked_bounds().upper.value, False),
        "DEFAULT_VAL": lambda m_self: m_self.val_to_lit(m_self.default.resolved_value),
        "VAL": lambda m_self: m_self.val_to_lit(m_self.resolved_value),
        "MSK": lambda m_self: " | ".join(
            f"(1 << {c.enum_var_name()})" for c in m_self.my_control_groups[m_self.bits.value].value
        ),
        "MIN_SIZE": lambda m_self: m_self.min_size,
        "MAX_SIZE": lambda m_self: m_self.max_size,
        "SIZE": lambda m_self: m_self.min_size,
        "MIN_QTY": lambda m_self: m_self.min_qty,
        "MAX_QTY": lambda m_self: (
            m_self.max_qty if m_self.max_qty is not None else m_self.default_max_qty_define
        ),
        "QTY": lambda m_self: m_self.min_qty,
        "TAG": lambda m_self, i: m_self.tags[i],
        "NUM_BACKUPS": lambda m_self: m_self.num_backups(),
        "MAX_COUNT": lambda m_self: m_self.max_child_list_counts(),
    }

    def val_define_name(self, val_type, i=None):
        """Return the name to use for a #define for a value of this type."""
        val_type_i = val_type if i is None else f"{val_type}{i}"
        assert i is None or (val_type == "TAG" and isinstance(i, int)), f"Invalid i arg ({i})."
        assert val_type in self.defines, f"Invalid define suffix: {val_type} with i: {i}."
        return f"{self.var_name(with_prefix=True).upper()}_{val_type_i}"

    def add_defines_condition(self):
        """Whether to use #defines for values or literals directly in code."""
        return self.add_defines

    def val_define_name_or_lit(self, val_type, i=None):
        """Return either the #define name or the literal value for a value of this type,
        depending on configuration."""
        if self.add_defines_condition():
            return self.val_define_name(val_type, i)
        else:
            return self.val_define_value(val_type, i)

    def val_define_value(self, val_type, i=None):
        """Return the value to use for a #define for a value of this type."""
        value_args = (self,) if i is None else (self, i)
        value = self.defines[val_type](*value_args)
        return value

    def val_defines(self):
        """Return all #defines needed for this element."""
        if not self.add_defines_condition():
            return []

        defines = []

        def _define(n, i=None):
            return defines.append((self.val_define_name(n, i), self.val_define_value(n, i)))

        if self.type in ["INT", "UINT", "NINT", "FLOAT", "BOOL"]:
            if self.value is not None:
                _define("VAL")
            else:
                min_check, max_check = self.checked_bounds()
                if min_check is not None:
                    _define("MIN_VAL")
                if max_check is not None:
                    _define("MAX_VAL")
            if self.bits:
                _define("MSK")
        elif self.type in ["BSTR", "TSTR"]:
            if self.value is not None:
                _define("VAL")
            if self.min_size is not None and self.min_size == self.max_size:
                _define("SIZE")
            else:
                if self.min_size is not None:
                    _define("MIN_SIZE")
                if self.max_size is not None:
                    _define("MAX_SIZE")
        if self.count_var_condition():
            if self.min_qty is not None and self.min_qty == self.max_qty:
                _define("QTY")
            else:
                if self.min_qty is not None:
                    _define("MIN_QTY")
                _define("MAX_QTY")
        if self.type in ["MAP", "LIST"]:
            _define("MAX_COUNT")
        if self.tags:
            for i in range(len(self.tags)):
                _define(f"TAG", i)
        if self.default is not None and self.type != "UNION":
            # The decoder sets a union's default through the default member's enum value.
            _define("DEFAULT_VAL")
        if self in (self.my_types[entry] for entry in self.entry_type_names):
            _define("NUM_BACKUPS")
        return defines

    def val_defines_recursive(self):
        """Return all #defines needed for this element and its children."""
        defines = []
        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            for child in self.value:
                defines.extend(child.val_defines_recursive())
        if self.type == "OTHER" and self.value not in self.entry_type_names:
            defines.extend(self.my_types[self.value].val_defines_recursive())
        if self.cbor is not None:
            defines.extend(self.cbor.val_defines_recursive())
        if self.key is not None:
            defines.extend(self.key.val_defines_recursive())
        defines.extend(self.val_defines())
        return defines

    def c_int_range(self):
        """The (min, max) values of the C integer type of this element."""
        bit_size = self.bit_size()
        if self.type == "UINT":
            return 0, UINT_MAX[bit_size]
        return INT_MIN[bit_size], INT_MAX[bit_size]

    def checked_bounds(self):
        """The checks of the min and max value bounds in C, as Bounds (see value_bounds()).

        None for a bound that needs no check: checks that always pass because of the range of the
        integer type in C are left out.
        """
        min_check, max_check = self.value_bounds()
        if self.type in ["INT", "UINT", "NINT"]:
            type_min, type_max = self.c_int_range()
            lowest, highest = self.int_bounds()
            if lowest is not None and lowest <= type_min:
                min_check = None
            if highest is not None and highest >= type_max:
                max_check = None
        return Bounds(min_check, max_check)

    def range_checks(self, access):
        """Return the code needed to check the size/value bounds of this element."""
        if self.type != "OTHER" and self.value is not None:
            return []
        if self.value_range_is_empty():
            return ["(zcbor_error(state, ZCBOR_ERR_WRONG_RANGE), false)"]  # Nothing matches.

        range_checks = []

        min_check, max_check = self.checked_bounds()

        if self.type in ["INT", "UINT", "NINT", "FLOAT", "BOOL"]:
            if self.value is not None:
                range_checks.append(f"({access} == {self.val_define_name_or_lit('VAL')})")
            else:
                if min_check is not None:
                    op = min_check.op
                    range_checks.append(f"({access} {op} {self.val_define_name_or_lit('MIN_VAL')})")
                if max_check is not None:
                    op = max_check.op
                    range_checks.append(f"({access} {op} {self.val_define_name_or_lit('MAX_VAL')})")
            if self.bits:
                range_checks.append(f"!({access} & ~({self.val_define_name_or_lit('MSK')}))")
        elif self.type in ["BSTR", "TSTR"]:
            if self.min_size is not None and self.min_size == self.max_size:
                range_checks.append(f"({access}.len == {self.val_define_name_or_lit('SIZE')})")
            else:
                if self.min_size is not None:
                    range_checks.append(f"({access}.len >= {self.val_define_name_or_lit('MIN_SIZE')})")
                if self.max_size is not None:
                    range_checks.append(f"({access}.len <= {self.val_define_name_or_lit('MAX_SIZE')})")
        elif self.type == "OTHER":
            if not self.my_types[self.value].single_func_impl_condition():
                range_checks.extend(self.my_types[self.value].range_checks(access))

        if range_checks:
            range_checks[0] = "((" + range_checks[0]
            range_checks[-1] = (
                range_checks[-1] + ") || (zcbor_error(state, ZCBOR_ERR_WRONG_RANGE), false))"
            )

        return range_checks

    def xcode_key(self, *, res_var, union_int):
        if self.mode == "decode" and self.unordered_maps and (union_int or {}).get("action") != "DROP":
            func, *arguments = self.key.single_func(
                res_var=res_var,
                access=self.key.val_access(res_var=res_var),
                union_int=union_int,
                ptr_result=True,
            )
            assert func is not None, "Function missing (union_int issue?)."
            x_args = xcode_args(*arguments)
            return [f"zcbor_unordered_map_search(ZCBOR_CUSTOM_CAST_FP({func}), {x_args})"]
        else:
            return [self.key.full_xcode(res_var=res_var, union_int=union_int)]

    def repeated_xcode(self, *, res_var, union_int=None):
        """Return the full code needed to encode/decode this element.

        Including children, key and cbor, excluding repetitions.
        """
        val_union_int = union_int if not self.key else None  # In maps, only pass union_int to key.
        range_checks = self.range_checks(self.val_access(res_var=res_var))

        def do_xcode_single_func_prim(inner_union_int=None):
            return self.xcode_single_func_prim(res_var=res_var, union_int=inner_union_int)

        xcoder = {
            "INT": do_xcode_single_func_prim,
            "UINT": lambda: do_xcode_single_func_prim(val_union_int),
            "NINT": lambda: do_xcode_single_func_prim(val_union_int),
            "FLOAT": do_xcode_single_func_prim,
            "BSTR": lambda: self.xcode_bstr(res_var=res_var),
            "TSTR": do_xcode_single_func_prim,
            "BOOL": do_xcode_single_func_prim,
            "NIL": do_xcode_single_func_prim,
            "UNDEF": do_xcode_single_func_prim,
            "ANY": do_xcode_single_func_prim,
            "LIST": lambda: self.xcode_list(res_var=res_var),
            "MAP": lambda: self.xcode_list(res_var=res_var),
            "GROUP": lambda: self.xcode_group(res_var=res_var, union_int=val_union_int),
            "UNION": lambda: self.xcode_union(res_var=res_var),
            "OTHER": lambda: do_xcode_single_func_prim(val_union_int),
        }[self.type]
        xcoders = []
        if self.key:
            xcoders.extend(self.xcode_key(res_var=res_var, union_int=union_int))
        if self.tags:
            xcoders.extend(self.xcode_tags(res_var=res_var))
        if self.mode == "decode":
            xcoders.append(xcoder())
            xcoders.extend(range_checks)
            if self.key and self.unordered_maps:
                xcoders.append("zcbor_elem_processed(state)")
        elif self.cbor_bstr_condition():
            xcoders.append(xcoder())
            xcoders.extend(self.range_checks("tmp_str"))
        else:
            xcoders.extend(range_checks)
            xcoders.append(xcoder())

        return "(%s)" % ((newl_ind + "&& ").join(xcoders),)

    def result_len(self):
        """Code for the size of the repeated part of this element."""
        if self.repeated_type_name() is None or self.is_unambiguous_repeated():
            return "0"
        else:
            return "sizeof(%s)" % self.repeated_type_name()

    def val_result_var(self):
        type_name = self.val_type_name()
        if self.type == "OTHER" and type_name == self.my_types[self.value].full_type_name():
            return self.my_types[self.value].full_result_var()
        elif self.type in ["LIST", "MAP", "GROUP", "UNION"] and len(self.value) == 1:
            if type_name == self.value[0].full_type_name():
                return self.value[0].full_result_var()
        return (self, "value")

    def repeated_result_var(self):
        if self.repeated_type_name() == self.val_type_name():
            return self.val_result_var()
        return (self, "repeated")

    def full_result_var(self):
        if self.full_type_name() == self.repeated_type_name():
            return self.repeated_result_var()
        return (self, "full")

    def _val_access(self, is_res_var):
        """
        C code "Path" to access this element's value variable, e.g. for assignment.
        If self is unambiguous, there is no variable, so return NULL.
        If the current result variable is ours, return the bare var_access() which is just
        struct_ptr_name.
        Otherwise, assume this elem is a direct member of the result struct, and add the
        member name to the access path.
        """
        if self.is_unambiguous_repeated():
            return "NULL"
        elif is_res_var:
            return self.var_access()
        return self.access_append(self.var_name())

    def val_access(self, *, res_var):
        return self._val_access(res_var == self.val_result_var())

    def repeated_val_access(self, *, res_var):
        return self._val_access(res_var == self.repeated_result_var())

    def full_val_access(self, *, res_var):
        return self._val_access(res_var == self.full_result_var())

    def multi_decode_w_backup_condition(self):
        """Whether to use zcbor_multi_decode_w_backup()/zcbor_present_decode_w_backup().

        The backup also restores the unordered map search state, which is needed if an
        iteration can fail after marking map entries as processed. The variants without backup
        only restore the payload and elem_count."""
        return (self.count_var_condition() or self.present_var_condition()) and (
            self.repeated_single_func_impl_condition() or self.repeated_fail_leaves_processed()
        )

    def full_xcode(self, *, res_var, union_int=None):
        """Return the full code needed to encode/decode this element.

        Including children, key, cbor, and repetitions.

        union_int is a dict with information from a union about the integer that this element
        starts with (see int_val()):
         - "action": How to decode it: "EXPECT" to use *_expect_union(), or "DROP" to skip it
           because it has been decoded into the choice variable.
         - "enum": An enum value to encode instead of the integer.
        It originates in xcode_union, and is propagated to first children until it reaches the
        first element, which has already been established to be an integer (via
        implicit_union_condition()).
        """
        if self.present_var_condition():
            if self.mode == "encode":
                func, *arguments = self.repeated_single_func(res_var=res_var, ptr_result=False)
                return f"(!{self.present_var_access()} || {func}({xcode_args(*arguments)}))"
            else:
                assert (
                    self.mode == "decode"
                ), f"This code needs self.mode to be 'decode', not {self.mode}."

                assign = self.safe_failable() and not self.repeated_single_func_impl_condition()
                default_assignment = None
                if self.default is not None:
                    default_value = (
                        self.default.enum_var_name()
                        if self.type == "UNION"
                        else (
                            "*(" + assign_tmp_str(self.val_define_name_or_lit("DEFAULT_VAL")) + ")"
                            if self.type in ["TSTR", "BSTR"]
                            else val_to_str(self.val_define_name_or_lit("DEFAULT_VAL"))
                        )
                    )
                    rep_val_access = self.repeated_val_access(res_var=res_var)
                    access = (
                        # The following is needed instead of choice_var_access() because we are
                        # outside repeated_val_access() which is where repeated_single_func() is
                        # usually added.
                        self.access_append_delimiter(rep_val_access, ".", self.choice_var_name())
                        if self.type == "UNION"
                        else self.val_access(res_var=res_var) if assign else rep_val_access
                    )
                    default_assignment = f"({access} = {default_value})"
                if assign:
                    decode_str = self.repeated_xcode(res_var=res_var, union_int=union_int)
                    return comma_operator(
                        default_assignment, f"({self.present_var_access()} = {decode_str})", "true"
                    )
                func, arg = self.repeated_single_func(res_var=res_var, ptr_result=True)
                present_func = (
                    "zcbor_present_decode"
                    if not self.multi_decode_w_backup_condition()
                    else "zcbor_present_decode_w_backup"
                )
                return comma_operator(
                    default_assignment,
                    f"({present_func}(&({self.present_var_access()}), ZCBOR_CUSTOM_CAST_FP({func}), {xcode_args(arg)}))",
                )

        elif self.count_var_condition():
            func, arg = self.repeated_single_func(res_var=res_var, ptr_result=True)

            multi_func = "zcbor_multi_decode" if self.mode == "decode" else "zcbor_multi_encode_minmax"
            if self.mode == "decode" and self.multi_decode_w_backup_condition():
                multi_func = "zcbor_multi_decode_w_backup"
            equal = self.min_qty == self.max_qty and self.min_qty is not None
            return f"{multi_func}(%s, %s, &%s, ZCBOR_CUSTOM_CAST_FP(%s), %s, %s)" % (
                self.val_define_name_or_lit("MIN_QTY" if not equal else "QTY"),
                self.val_define_name_or_lit("MAX_QTY" if not equal else "QTY"),
                self.count_var_access(),
                func,
                xcode_args("*" + arg if arg != "NULL" and self.result_len() != "0" else arg),
                self.result_len(),
            )
        else:
            return self.repeated_xcode(res_var=res_var, union_int=union_int)

    def xcode(self, *, res_var):
        """Return the body of the encoder/decoder function for this element."""
        return self.full_xcode(res_var=res_var)

    def xcoders(self):
        """Recursively return a list of the bodies of the encoder/decoder functions for
        this element and its children + key + cbor.
        """
        self.check_code_limits()
        if self.type in ["LIST", "MAP", "GROUP", "UNION"]:
            for child in self.value:
                for xcoder in child.xcoders():
                    yield xcoder
        if self.cbor:
            for xcoder in self.cbor.xcoders():
                yield xcoder
        if self.key:
            for xcoder in self.key.xcoders():
                yield xcoder
        if self.type == "OTHER" and self.value not in self.entry_type_names:
            for xcoder in self.my_types[self.value].xcoders():
                yield xcoder
        if self.repeated_single_func_impl_condition():
            func_name = self.repeated_xcode_func_name()
            yield XcoderTuple(
                self.repeated_xcode(res_var=self.repeated_result_var()),
                func_name,
                self.repeated_type_name(),
            )
        if self.single_func_impl_condition():
            func_name = self.xcode_func_name()
            xcode_body = self.xcode(res_var=self.full_result_var())
            yield XcoderTuple(xcode_body, func_name, self.full_type_name())

    def public_xcode_func_sig(self):
        body = self.full_xcode(res_var=self.full_result_var())
        type_name = self.full_type_name() if struct_ptr_name(self.mode) in body else "void"
        return f"""
int cbor_{self.xcode_func_name()}(
		{"const " if self.mode == "decode" else ""}uint8_t *payload, size_t payload_len,
		{"" if self.mode == "decode" else "const "}{type_name} *{struct_ptr_name(self.mode)},
		{"size_t *payload_len_out"})"""


class CodeRenderer:
    def __init__(
        self,
        *,
        entry_types,
        modes,
        print_time=defaults["print_time"],
        default_max_qty=defaults["default_max_qty"],
        git_sha="",
        file_header="",
        default_max_qty_define="ZCBOR_DEFAULT_MAX_QTY",
    ):
        super(CodeRenderer, self).__init__()
        self.entry_types = entry_types
        self.print_time = print_time
        self.default_max_qty = default_max_qty
        self.default_max_qty_define = default_max_qty_define

        self.sorted_types = dict()
        self.functions = dict()
        self.type_defs = dict()
        self.defines = dict()

        if isinstance(modes, str):
            modes = [modes]
        assert isinstance(modes, list), "modes must be a list of strings."

        self.needs_map_smart_search = {"encode": False, "decode": False}

        # Sort type definitions so the typedefs will come in the correct order in the header file
        # and the function in the correct order in the c file.
        for mode in modes:
            self.sorted_types[mode] = list(
                sorted(self.entry_types[mode], key=lambda _type: _type.depends_on(), reverse=False)
            )

            self.functions[mode] = self.unique_funcs(mode)
            self.functions[mode] = self.used_funcs(mode)
            self.type_defs[mode] = self.unique_types(mode)
            self.defines[mode] = self.unique_defines(mode)

            if mode == "decode":
                self.needs_map_smart_search[mode] = any(
                    t.elem_needs_map_smart_search(False) for t in self.sorted_types[mode]
                )

        self.version = __version__

        if git_sha:
            self.version += f"-{git_sha}"

        self.file_header = file_header.strip() + "\n\n" if file_header.strip() else ""
        self.file_header += f"""Generated using zcbor version {self.version}
https://github.com/nordicsemi/zcbor{'''
at: ''' + datetime.now().strftime('%Y-%m-%d %H:%M:%S') if self.print_time else ''}"""

    def header_guard(self, file_name):
        return path.basename(file_name).replace(".", "_").replace("-", "_").upper() + "__"

    def unique_types(self, mode):
        """Return a list of typedefs for all defined types, with duplicate typedefs
        removed.
        """
        type_names = {}
        out_types = []
        for mtype in self.sorted_types[mode]:
            for type_def in mtype.type_def():
                type_name = type_def[1]
                if type_name not in type_names.keys():
                    type_names[type_name] = type_def[0]
                    out_types.append(type_def)
                else:
                    assert "".join(type_names[type_name]) == "".join(type_def[0]), f"""
Two elements share the type name {type_name}, but their implementations are not identical.
Please change one or both names. They are
{linesep.join(type_names[type_name])}
and
{linesep.join(type_def[0])}"""
        return out_types

    def unique_funcs(self, mode):
        """Return a list of encoder/decoder functions for all defined types, with duplicate
        functions removed.
        """
        func_names = {}
        out_types = []
        for mtype in self.sorted_types[mode]:
            xcoders = list(mtype.xcoders())
            for funcType in xcoders:
                func_xcode = funcType[0]
                func_name = funcType[1]
                if func_name not in func_names.keys():
                    func_names[func_name] = funcType
                    out_types.append(funcType)
                elif func_names[func_name][0] != func_xcode:
                    raise CddlParsingError(
                        f"Two different elements get the same C function name {func_name}. "
                        "Add labels (e.g. [a: {...}, b: {...}]) or rename a type to make the "
                        "names distinct."
                    )

        return out_types

    def used_funcs(self, mode):
        """Return a list of encoder/decoder functions for all defined types, with unused
        functions removed.
        """
        mod_entry_types = [
            XcoderTuple(
                func_type.xcode(res_var=func_type.full_result_var()),
                func_type.xcode_func_name(),
                func_type.full_type_name(),
            )
            for func_type in self.entry_types[mode]
        ]
        out_types = [func_type for func_type in mod_entry_types]
        full_code = "".join([func_type[0] for func_type in mod_entry_types])
        for func_type in reversed(self.functions[mode]):
            func_name = func_type[1]
            if func_type not in mod_entry_types and getrp(r"%s\W" % func_name).search(full_code):
                full_code += func_type[0]
                out_types.append(func_type)
        return list(reversed(out_types))

    def unique_defines(self, mode):
        """Return a mode-independent list of #defines for all defined types."""
        chosen = dict()
        defines = list(chain(*(xcoder.val_defines_recursive() for xcoder in self.sorted_types[mode])))

        for name, body in defines:
            if name not in chosen:
                chosen[name] = body
            elif chosen[name] != body:
                raise ValueError(f"Two different '#define {name}': ({body} != {chosen[name]}).")
        return list(sorted(f"#define {name} ({body})" for name, body in chosen.items()))

    def render_forward_declaration(self, xcoder, mode):
        """Render a single decoding function with signature and body."""
        return f"""
static bool {xcoder.func_name}(zcbor_state_t *state, {"" if mode == "decode" else "const "}{
            xcoder.type_name
            if struct_ptr_name(mode) in xcoder.body else "void"} *{struct_ptr_name(mode)});
            """.strip()

    def find_cast_func_calls(self, body):
        # Define the subroutine "paren" that matches parenthesised expressions.
        paren_re = r"(?(DEFINE)(?P<paren>\(((?>[^\(\)]+|(?&paren))*)\)))"
        # This uses "paren" to match a single argument to a function.
        arg_re = rf"([^,\(\)]|(?&paren))+"
        # Match a function pointer argument to a function.
        func_re = rf"ZCBOR_CUSTOM_CAST_FP\((?P<func>{arg_re})\)"
        # Match a triplet of function pointer, state arg, and result arg.
        call_re = rf"{func_re}, (?P<state>{arg_re}), (?P<arg>{arg_re})"
        multi_re = (
            rf"{paren_re}zcbor_multi_(en|de)code(_minmax)?(_w_backup)?\(({arg_re},){{3}} {call_re}"
        )
        present_re = rf"{paren_re}zcbor_present_(en|de)code(_w_backup)?\({arg_re}, {call_re}\)"
        map_re = rf"{paren_re}zcbor_unordered_map_search\({call_re}\)"
        all_funcs = chain(
            getrp(multi_re).finditer(body),
            getrp(present_re).finditer(body),
            getrp(map_re).finditer(body),
        )
        return list((m.group("func"), m.group("state"), m.group("arg")) for m in all_funcs)

    def render_arg_check(self, calls):
        """Check that the arguments to the calls have the right type.

        This is used for calls where the function pointer is cast to zcbor_decoder_t or
        zcbor_encoder_t, so the compiler can check that the arguments are correct."""

        call_strs = list(f"{func}({state}, {arg});" for func, state, arg in calls)
        if not call_strs:
            return ""
        call_expr = "\n		".join(call_strs)
        return f"""
	if (false) {{
		/* For testing that the types of the arguments are correct.
		 * A compiler error here means a bug in zcbor.
		 */
		{call_expr}
	}}
"""

    def render_function(self, xcoder, mode):
        body = xcoder.body
        return f"""
static bool {xcoder.func_name}(
		zcbor_state_t *state, {"" if mode == "decode" else "const "}{
            xcoder.type_name
            if struct_ptr_name(mode) in body else "void"} *{struct_ptr_name(mode)})
{{
	zcbor_log("%s\\r\\n", __func__);
	{"" if struct_ptr_name(mode) in body else f"(void){struct_ptr_name(mode)};"}
	{"struct zcbor_string tmp_str;" if "tmp_str" in body else ""}
	{"bool int_res;" if "int_res" in body else ""}

	bool res = ({body});
{self.render_arg_check(self.find_cast_func_calls(body))}
	log_result(state, res, __func__);
	return res;
}}""".replace("	\n", "")  # call replace() to remove empty lines.

    def _calculate_elem_state_requirements(self, xcoder, mode):
        """Calculate state and flag requirements for unordered maps."""
        base_states = f"{xcoder.val_define_name_or_lit('NUM_BACKUPS')} + ZCBOR_EXTRA_STATES"
        if not (
            xcoder.unordered_maps
            and mode == "decode"
            and (num_flags := xcoder.num_map_search_flags()) not in ("", "0")
        ):
            # No flags needed.
            entry_func = "zcbor_entry_function_encode" if mode == "encode" else "zcbor_entry_function"
            return "", base_states, entry_func, []

        # Calculate total_states at compile time (because it depends on sizeof(zcbor_state_t))
        num_flags_var = f"const size_t num_flags = {num_flags};"
        total_states = base_states + f" + ZCBOR_FLAG_STATES(num_flags)"
        entry_func = "zcbor_entry_function_with_elem_states"
        extra_args = ["num_flags"]

        return num_flags_var, total_states, entry_func, extra_args

    def render_entry_function(self, xcoder, mode):
        """Render a single entry function (API function) with signature and body."""
        func_name, func_arg = (xcoder.xcode_func_name(), struct_ptr_name(mode))
        elem_count = "ZCBOR_LARGE_ELEM_COUNT" if mode == "decode" else "0"

        arg_list = [
            "payload",
            "payload_len",
            f"{func_arg}",
            "payload_len_out",
            "states",
            f"ZCBOR_CUSTOM_CAST_FP({func_name})",
            "sizeof(states) / sizeof(zcbor_state_t)",
            f"{elem_count}",
        ]

        num_flags_var, num_states, entry_func, extra_args = self._calculate_elem_state_requirements(
            xcoder, mode
        )
        arg_list += extra_args

        return f"""
{xcoder.public_xcode_func_sig()}
{{
	{num_flags_var}
	zcbor_state_t states[{num_states}];
{self.render_arg_check(((func_name, "states", func_arg),))}
	return {entry_func}({', '.join(arg_list)});
}}""".replace("	\n", "")  # call replace() to remove empty lines.

    def render_file_header(self, line_prefix):
        lp = line_prefix
        return (f"\n{lp} " + self.file_header.replace("\n", f"\n{lp} ")).replace(" \n", "\n")

    def render_smart_search_check(self):
        return """
#ifndef ZCBOR_MAP_SMART_SEARCH
#error "This file needs ZCBOR_MAP_SMART_SEARCH to function"
#endif
"""

    def render_c_file(self, header_file_name, mode):
        """Render the entire generated C file contents."""
        log_result_define = """#define log_result(state, result, func) \
do { \\
	if (!result) { \\
		zcbor_trace_file(state); \\
		zcbor_log("%s error: %s\\r\\n", func, zcbor_error_str(zcbor_peek_error(state))); \\
	} else { \\
		zcbor_log("%s success\\r\\n", func); \\
	} \\
} while(0)"""
        return f"""/*{self.render_file_header(" *")}
 */

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include "zcbor_{mode}.h"
#include "{header_file_name}"
#include "zcbor_print.h"

{self.render_cast_macro(mode)}

{self.render_smart_search_check() if self.needs_map_smart_search[mode] else ''}
{log_result_define}

{linesep.join([self.render_forward_declaration(xcoder, mode) for xcoder in self.functions[mode]])}

{linesep.join([self.render_function(xcoder, mode) for xcoder in self.functions[mode]])}

{linesep.join([self.render_entry_function(xcoder, mode) for xcoder in self.entry_types[mode]])}
"""

    def render_h_file(self, type_def_file, header_guard, mode):
        """Render the entire generated header file contents."""
        return f"""/*{self.render_file_header(" *")}
 */

#ifndef {header_guard}
#define {header_guard}

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include "{type_def_file}"

#ifdef __cplusplus
extern "C" {{
#endif

{(linesep * 2).join([f"{xcoder.public_xcode_func_sig()};" for xcoder in self.entry_types[mode]])}


#ifdef __cplusplus
}}
#endif

#endif /* {header_guard} */
"""

    def render_cast_macro(self, mode):
        """Render a macro that casts the function pointer to the correct type."""
        # The enums (from control groups) are never function arguments, and must be left out
        # because they are compatible with integer types, so e.g. two enums would clash.
        type_names = [n for _, n in self.type_defs[mode] if not n.startswith("enum ")]
        if not type_names:
            return "#define ZCBOR_CUSTOM_CAST_FP(func) ZCBOR_CAST_FP(func)"
        c = "" if mode == "decode" else "const "
        lines = list(f"bool(*)(zcbor_state_t *, {c}{n} *): " for n in type_names)
        maxline = max(len(line) for line in lines)
        lines = (line.ljust(maxline) + f"((zcbor_{mode}r_t *)func)" for line in lines)
        body = ", \\\n\t".join(lines)
        return f"""#define ZCBOR_CUSTOM_CAST_FP(func) _Generic((func), \\
	{body}, \\
	default: ZCBOR_CAST_FP(func))"""

    def render_type_file(self, header_guard, modes):
        defines = self.defines[modes[0]]
        if any(self.defines[mode] != defines for mode in modes[1:]):
            raise ValueError("Encode and decode produced different #defines for the shared header.")
        defines_doc = "/** Generated #defines (because of --defines). Edit at your own risk. */"
        body = (linesep + linesep).join(
            [
                f"{typedef[1]} {{{linesep}{linesep.join(typedef[0][1:])};"
                for typedef in self.type_defs[modes[0]]
            ]
        )
        return f"""/*{self.render_file_header(" *")}
 */

#ifndef {header_guard}
#define {header_guard}

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include "zcbor_common.h"

#ifdef __cplusplus
extern "C" {{
#endif

/** Which value for --default-max-qty this file was created with.
 *
 *  This can be safely edited.
 *
 *  See `zcbor --help` for more information about --default-max-qty
 */
#define {self.default_max_qty_define} {self.default_max_qty}
{((linesep * 2) + defines_doc + linesep + (linesep).join(defines) + (linesep)) if defines else ""}
{body}

#ifdef __cplusplus
}}
#endif

#endif /* {header_guard} */
"""

    def render_cmake_file(
        self, target_name, h_files, c_files, type_file, output_c_dir, output_h_dir, cmake_dir
    ):
        include_dirs = sorted(
            set(
                (
                    (Path(output_h_dir)),
                    (Path(type_file.name).parent),
                    *((Path(h.name).parent) for h in h_files.values()),
                )
            )
        )
        add_smart_search = any(self.needs_map_smart_search[mode] for mode in ("decode", "encode"))
        smart_search = f"\ntarget_compile_definitions({target_name} PUBLIC ZCBOR_MAP_SMART_SEARCH)\n"

        def relativify(p):
            try:
                return PurePosixPath(
                    Path("${CMAKE_CURRENT_LIST_DIR}") / path.relpath(Path(p), cmake_dir)
                )
            except ValueError:
                # On Windows, the above will fail if the paths are on different drives.
                return Path(p).absolute().as_posix()

        return f"""\
#{self.render_file_header("#")}
#

add_library({target_name})
target_sources({target_name} PRIVATE
    {relativify(Path(output_c_dir, "zcbor_decode.c"))}
    {relativify(Path(output_c_dir, "zcbor_encode.c"))}
    {relativify(Path(output_c_dir, "zcbor_common.c"))}
    {relativify(Path(output_c_dir, "zcbor_print.c"))}
    {(linesep + "    ").join(((str(relativify(c.name))) for c in c_files.values()))}
    )
target_include_directories({target_name} PUBLIC
    {(linesep + "    ").join(((str(relativify(f)) for f in include_dirs)))}
    )
{f'{smart_search}' if add_smart_search else ''}"""

    def render(
        self,
        modes,
        h_files,
        c_files,
        type_file,
        include_prefix,
        cmake_file=None,
        output_c_dir=None,
        output_h_dir=None,
        quiet=False,
    ):
        for mode in modes:
            h_name = Path(include_prefix, Path(h_files[mode].name).name)

            # Create and populate the generated c and h file.
            makedirs(path.dirname(Path(c_files[mode].name).absolute()), exist_ok=True)

            type_def_name = Path(include_prefix, Path(type_file.name).name)

            print_unless_quiet(quiet, "Writing to " + c_files[mode].name)
            c_files[mode].write(self.render_c_file(h_name, mode))

            print_unless_quiet(quiet, "Writing to " + h_files[mode].name)
            h_files[mode].write(
                self.render_h_file(type_def_name, self.header_guard(h_files[mode].name), mode)
            )

        print_unless_quiet(quiet, "Writing to " + type_file.name)
        type_file.write(self.render_type_file(self.header_guard(type_file.name), modes))

        if cmake_file:
            print_unless_quiet(quiet, "Writing to " + cmake_file.name)
            cmake_file.write(
                self.render_cmake_file(
                    Path(cmake_file.name).stem,
                    h_files,
                    c_files,
                    type_file,
                    output_c_dir,
                    output_h_dir,
                    Path(cmake_file.name).absolute().parent,
                )
            )


def int_or_str(arg):
    try:
        return int(arg)
    except ValueError:
        if getrp(r"\A\w+\Z").match(arg) is not None:
            return arg
    raise ArgumentTypeError(
        "Argument must be an integer or a string with only letters, numbers, or '_'."
    )


def parse_args():

    parent_parser = ArgumentParser(add_help=False)

    parent_parser.add_argument(
        "-c",
        "--cddl",
        required=True,
        type=str,
        action="append",
        help="""Path to one or more input CDDL file(s). Passing multiple files is equivalent to
concatenating them.""",
    )
    parent_parser.add_argument(
        "--no-prelude",
        required=False,
        action="store_true",
        default=False,
        help=f"""Exclude the standard CDDL prelude from the build. The prelude can be viewed at
{PRELUDE_PATH.relative_to(PACKAGE_PATH)} in the repo, or together with the script.""",
    )
    parent_parser.add_argument(
        "-v",
        "--verbose",
        required=False,
        action="store_true",
        default=False,
        help="Print more information while parsing CDDL and generating code.",
    )
    parent_parser.add_argument(
        "-q",
        "--quiet",
        required=False,
        action="store_true",
        default=False,
        help="Print less information while parsing CDDL and generating code.",
    )

    parser = ArgumentParser(
        description="""Parse a CDDL file and validate/convert between YAML, JSON, and CBOR.
Can also generate C code for validation/encoding/decoding of CBOR."""
    )

    parser.add_argument("--version", action="version", version=f"zcbor {__version__}")

    subparsers = parser.add_subparsers()
    code_parser = subparsers.add_parser(
        "code",
        description="""Parse a CDDL file and produce C code that validates and xcodes CBOR.
The output from this script is a C file and a header file. The header file
contains typedefs for all the types specified in the cddl input file, as well
as declarations to xcode functions for the types designated as entry types when
running the script. The c file contains all the code for decoding and validating
the types in the CDDL input file. All types are validated as they are xcoded.

Where a `bstr .cbor <Type>` is specified in the CDDL, AND the Type is an entry
type (or an alias of one), the xcoder will not xcode the string, only provide a
pointer into the payload buffer. This is useful to reduce the size of typedefs,
or to break up decoding. Using this mechanism is necessary when the CDDL
contains self-referencing types, since the C type cannot be self referencing.

This script requires 'regex' for lookaround functionality not present in 're'.""",
        formatter_class=RawDescriptionHelpFormatter,
        parents=[parent_parser],
    )

    code_parser.add_argument(
        "--default-max-qty",
        "--dq",
        required=False,
        type=int_or_str,
        default=defaults["default_max_qty"],
        help="""Default maximum number of repetitions when no maximum
is specified. This is needed to construct complete C types.

The default_max_qty can usually be set to a text symbol if desired,
to allow it to be configurable when building the code. This is not always
possible, as sometimes the value is needed for internal computations.
If so, the script will raise an exception. Default: %(default)s""",
    )
    code_parser.add_argument(
        "--output-c",
        "--oc",
        required=False,
        type=str,
        help="""Path to output C file. If both --decode and --encode are specified, _decode and
_encode will be appended to the filename when creating the two files. If not
specified, the path and name will be based on the --output-cmake file. A 'src'
directory will be created next to the cmake file, and the C file will be
placed there with the same name (except the file extension) as the cmake file.""",
    )
    code_parser.add_argument(
        "--output-h",
        "--oh",
        required=False,
        type=str,
        help="""Path to output header file. If both --decode and --encode are specified, _decode and
_encode will be appended to the filename when creating the two files. If not
specified, the path and name will be based on the --output-cmake file. An 'include'
directory will be created next to the cmake file, and the C file will be
placed there with the same name (except the file extension) as the cmake file.""",
    )
    code_parser.add_argument(
        "--output-h-types",
        "--oht",
        required=False,
        type=str,
        help="""Path to output header file with typedefs (shared between decode and encode).
If not specified, the path and name will be taken from the output header file
(--output-h), with '_types' added to the file name.""",
    )
    code_parser.add_argument(
        "--copy-sources",
        required=False,
        action="store_true",
        default=False,
        help="""Copy the non-generated source files (zcbor_*.c/h) into the same directories as the
generated files.""",
    )
    code_parser.add_argument(
        "--output-cmake",
        required=False,
        type=str,
        help="""Path to output CMake file. The filename of the CMake file without '.cmake' is used
as the name of the CMake target in the file.
The CMake file defines a CMake target with the zcbor source files and the
generated file as sources, and the zcbor header files' and generated header
files' folders as include_directories.
Add it to your project via include() in your CMakeLists.txt file, and link the
target to your program.
This option works with or without the --copy-sources option.""",
    )
    code_parser.add_argument(
        "-t",
        "--entry-types",
        required=True,
        type=str,
        nargs="+",
        help="Names of the types which should have their xcode functions exposed.",
    )
    code_parser.add_argument(
        "-d",
        "--decode",
        required=False,
        action="store_true",
        default=False,
        help="Generate decoding code. Either --decode or --encode or both must be specified.",
    )
    code_parser.add_argument(
        "-e",
        "--encode",
        required=False,
        action="store_true",
        default=False,
        help="Generate encoding code. Either --decode or --encode or both must be specified.",
    )
    code_parser.add_argument(
        "--time-header",
        required=False,
        action="store_true",
        default=defaults["print_time"],
        help="Put the current time in a comment in the generated files.",
    )
    code_parser.add_argument(
        "--git-sha-header",
        required=False,
        action="store_true",
        default=False,
        help="Put the current git sha of zcbor in a comment in the generated files.",
    )
    code_parser.add_argument(
        "-b",
        "--default-bit-size",
        required=False,
        type=int,
        default=defaults["default_bit_size"],
        choices=[8, 16, 32, 64],
        help="""Default bit size of integers in code. When integers have no explicit bounds,
assume they have this bit width. Recommended to follow the bit width of the architecture
the code will be running on. Default: %(default)s""",
    )
    code_parser.add_argument(
        "--include-prefix",
        default="",
        help="""When #include'ing generated files, add this path prefix to the filename.""",
    )
    code_parser.add_argument(
        "-s",
        "--short-names",
        required=False,
        action="store_true",
        default=False,
        help="""Attempt to make most generated struct member names shorter. This might make some
names identical which will cause a compile error. If so, tweak the CDDL labels
or layout, or disable this option. This might also make enum names different
from the corresponding union members.""",
    )
    code_parser.add_argument(
        "--file-header",
        required=False,
        type=str,
        default="",
        help="""Header to be included in the comment at the top of generated files, e.g. copyright.
Can be a string or a path to a file. If interpreted as a path to an existing file,
the file's contents will be used.""",
    )
    code_parser.add_argument(
        "--defines",
        required=False,
        action="store_true",
        default=False,
        help="""Make #defines for all magic numbers in generated code, and place them in the
generated header file with typedefs (--output-h-types). This is off by default because it may
create naming conflicts that don't show up otherwise.""",
    )
    code_parser.add_argument(
        "--unordered-maps",
        required=False,
        action="store_true",
        default=False,
        help="""[EXPERIMENTAL] Generate code in such a way that it can decode maps with unknown
element order.
When enabled, the generated code will use the zcbor_unordered_map_*() API to decode data
whenever inside a map.
zcbor detects from the CDDL whether ZCBOR_MAP_SMART_SEARCH is needed and enables it in the generated
cmake file if so.
Enabling --unordered-maps places some restrictions on the level of ambiguity allowed between map
keys in a map.
This option only affects decoding (--decode/-d).""",
    )
    code_parser.set_defaults(process=process_code)

    validate_parent_parser = ArgumentParser(add_help=False)
    validate_parent_parser.add_argument(
        "-i",
        "--input",
        required=True,
        type=str,
        help="""Input data file. The option --input-as specifies how to interpret the contents.
Use "-" to indicate stdin.""",
    )
    validate_parent_parser.add_argument(
        "--input-as",
        required=False,
        choices=["yaml", "json", "cbor", "cborhex"],
        help="""Which format to interpret the input file as.
If omitted, the format is inferred from the file name.
.yaml, .yml => YAML, .json => JSON, .cborhex => CBOR as hex string, everything else => CBOR""",
    )
    validate_parent_parser.add_argument(
        "-t",
        "--entry-type",
        required=True,
        type=str,
        help="""Name of the type (from the CDDL) to interpret the data as.""",
    )
    validate_parent_parser.add_argument(
        "--default-max-qty",
        "--dq",
        required=False,
        type=int,
        default=defaults["default_max_qty_validate"],
        help="""Default maximum number of repetitions when no maximum is specified.
It is only relevant when handling data that will be decoded by generated code.
If omitted, a large number will be used. Default: 0x%(default)x""",
    )
    validate_parent_parser.add_argument(
        "--yaml-compatibility",
        required=False,
        action="store_true",
        default=False,
        help="""Whether to convert CBOR-only values to YAML-compatible ones
(when converting from CBOR), or vice versa (when converting to CBOR).

When this is enabled, all CBOR data is guaranteed to convert into YAML/JSON.
JSON and YAML do not support all data types that CBOR/CDDL supports.
bytestrings (BSTR), tags, undefined, and maps with non-text keys need
special handling. See the zcbor README for more information.""",
    )

    validate_parser = subparsers.add_parser(
        "validate",
        description="""Read CBOR, YAML, or JSON data from file or stdin and validate
it against a CDDL schema file.
        """,
        parents=[parent_parser, validate_parent_parser],
    )

    validate_parser.set_defaults(process=process_validate)

    convert_parser = subparsers.add_parser(
        "convert",
        description="""Parse a CDDL file and validate/convert between CBOR and YAML/JSON.
The script decodes the CBOR/YAML/JSON data from a file or stdin
and verifies that it conforms to the CDDL description.
The script fails if the data does not conform.
'zcbor validate' can be used if only validate is needed.""",
        parents=[parent_parser, validate_parent_parser],
    )

    convert_parser.add_argument(
        "-o",
        "--output",
        required=True,
        type=str,
        help="""Output data file. The option --output-as specifies how to interpret the contents.
 Use "-" to indicate stdout.""",
    )
    convert_parser.add_argument(
        "--output-as",
        required=False,
        choices=["yaml", "json", "cbor", "cborhex", "c_code"],
        help="""Which format to interpret the output file as.
If omitted, the format is inferred from the file name.
.yaml, .yml => YAML, .json => JSON, .c, .h => C code,
.cborhex => CBOR as hex string, everything else => CBOR""",
    )
    convert_parser.add_argument(
        "--c-code-var-name",
        required=False,
        type=str,
        help="""Only relevant together with '--output-as c_code' or .c files.""",
    )
    convert_parser.add_argument(
        "--c-code-columns",
        required=False,
        type=int,
        default=0,
        help="""Only relevant together with '--output-as c_code' or .c files.
The number of bytes per line in the variable instantiation. If omitted, the
entire declaration is a single line.""",
    )
    convert_parser.add_argument(
        "--output-canonical",
        required=False,
        action="store_true",
        default=False,
        help="""If the output data is CBOR, use canonical CBOR rules.
(no indefinite length lists, minimally encoded floats, map elements sorted by key value).""",
    )
    convert_parser.set_defaults(process=process_convert)

    args = parser.parse_args()

    if hasattr(args, "decode") and not args.decode and not args.encode:
        parser.error("Please specify at least one of --decode or --encode.")

    if hasattr(args, "output_c"):
        if not args.output_c or not args.output_h:
            if not args.output_cmake:
                parser.error(
                    "Please specify both --output-c and --output-h "
                    "unless --output-cmake is specified."
                )

    return args


def format_parsing_error(exc):
    notes = getattr(exc, "__notes__", getattr(exc, "zcbor_notes", []))
    return "\n".join(("CDDL parsing error:",) + exc.args + tuple(notes))


def process_code(args):
    modes = list()
    if args.decode:
        modes.append("decode")
    if args.encode:
        modes.append("encode")

    if args.file_header and Path(args.file_header).exists():
        args.file_header = Path(args.file_header).read_text(encoding="utf-8")

    if args.output_cmake:
        proj_name = Path(args.output_cmake).parts[-1].replace(".cmake", "")
    else:
        proj_name = Path(args.cddl[0]).parts[-1].replace(".cddl", "")

    proj_name_as_symbol = getrp(r"[^\w\d]+").sub("_", proj_name).strip("_")
    default_max_qty_define = f"ZCBOR_{proj_name_as_symbol.upper()}_DEFAULT_MAX_QTY"
    print_unless_quiet(
        args.quiet, f"Parsing CDDL file(s) for project '{proj_name}':\n" + ",\n".join(args.cddl)
    )

    cddl_contents = linesep.join((Path(c).read_text(encoding="utf-8") for c in args.cddl))

    cddl_res = dict()
    for mode in modes:
        try:
            cddl_res[mode] = CodeGenerator.from_cddl(
                mode=mode,
                cddl_string=cddl_contents,
                prelude=not args.no_prelude,
                entry_type_names=args.entry_types,
                add_defines=args.defines,
                default_bit_size=args.default_bit_size,
                unordered_maps=args.unordered_maps,
                short_names=args.short_names,
                default_max_qty_define=default_max_qty_define,
            )
        except CddlParsingError as e:
            print(format_parsing_error(e))
            sys.exit(1)

    # Parsing is done, pretty print the result.
    verbose_print(args.verbose, "Parsed CDDL types:")
    for mode in modes:
        verbose_pprint(args.verbose, cddl_res[mode].my_types)

    git_sha = ""
    if args.git_sha_header:
        if "zcbor.py" in sys.argv[0]:
            git_args = ["git", "rev-parse", "--verify", "--short", "HEAD"]
            git_sha = (
                Popen(git_args, cwd=PACKAGE_PATH, stdout=PIPE).communicate()[0].decode("utf-8").strip()
            )
        else:
            git_sha = __version__

    def create_and_open(path):
        Path(path).absolute().parent.mkdir(parents=True, exist_ok=True)
        return Path(path).open("w", encoding="utf-8")

    if args.output_cmake:
        cmake_dir = Path(args.output_cmake).parent
        output_cmake = create_and_open(args.output_cmake)
        filenames = proj_name
    else:
        output_cmake = None

    def add_mode_to_fname(filename, mode):
        name = Path(filename).stem + "_" + mode + Path(filename).suffix
        return Path(filename).with_name(name)

    output_c = dict()
    output_h = dict()
    out_c = args.output_c if (len(modes) == 1 and args.output_c) else None
    out_h = args.output_h if (len(modes) == 1 and args.output_h) else None
    for mode in modes:
        output_c[mode] = create_and_open(
            out_c or add_mode_to_fname(args.output_c or Path(cmake_dir, "src", f"{filenames}.c"), mode)
        )
        output_h[mode] = create_and_open(
            out_h
            or add_mode_to_fname(args.output_h or Path(cmake_dir, "include", f"{filenames}.h"), mode)
        )

    out_c_parent = Path(output_c[modes[0]].name).parent
    out_h_parent = Path(output_h[modes[0]].name).parent

    output_h_types = create_and_open(
        args.output_h_types
        or (args.output_h and Path(args.output_h).with_name(Path(args.output_h).stem + "_types.h"))
        or Path(cmake_dir, "include", filenames + "_types.h")
    )

    try:
        renderer = CodeRenderer(
            entry_types={
                mode: [cddl_res[mode].my_types[entry] for entry in args.entry_types] for mode in modes
            },
            modes=modes,
            print_time=args.time_header,
            default_max_qty=args.default_max_qty,
            git_sha=git_sha,
            file_header=args.file_header,
            default_max_qty_define=default_max_qty_define,
        )
    except CddlParsingError as e:
        print(format_parsing_error(e))
        sys.exit(1)

    c_code_dir = C_SRC_PATH
    h_code_dir = C_INCLUDE_PATH

    if args.copy_sources:
        new_c_code_dir = out_c_parent
        new_h_code_dir = out_h_parent
        copyfile(Path(c_code_dir, "zcbor_decode.c"), Path(new_c_code_dir, "zcbor_decode.c"))
        copyfile(Path(c_code_dir, "zcbor_encode.c"), Path(new_c_code_dir, "zcbor_encode.c"))
        copyfile(Path(c_code_dir, "zcbor_common.c"), Path(new_c_code_dir, "zcbor_common.c"))
        copyfile(Path(c_code_dir, "zcbor_print.c"), Path(new_c_code_dir, "zcbor_print.c"))
        copyfile(Path(h_code_dir, "zcbor_decode.h"), Path(new_h_code_dir, "zcbor_decode.h"))
        copyfile(Path(h_code_dir, "zcbor_encode.h"), Path(new_h_code_dir, "zcbor_encode.h"))
        copyfile(Path(h_code_dir, "zcbor_common.h"), Path(new_h_code_dir, "zcbor_common.h"))
        copyfile(Path(h_code_dir, "zcbor_tags.h"), Path(new_h_code_dir, "zcbor_tags.h"))
        copyfile(Path(h_code_dir, "zcbor_print.h"), Path(new_h_code_dir, "zcbor_print.h"))
        c_code_dir = new_c_code_dir
        h_code_dir = new_h_code_dir

    renderer.render(
        modes,
        output_h,
        output_c,
        output_h_types,
        args.include_prefix,
        output_cmake,
        c_code_dir,
        h_code_dir,
        quiet=args.quiet,
    )


def parse_cddl(args):
    cddl_contents = linesep.join((Path(c).read_text(encoding="utf-8") for c in args.cddl))
    try:
        cddl_res = DataTranslator.from_cddl(
            cddl_string=cddl_contents,
            prelude=not args.no_prelude,
            default_max_qty=args.default_max_qty,
        )
        if args.entry_type not in cddl_res.my_types:
            raise DataTranslator.unknown_type_error(
                args.entry_type, cddl_res.my_control_groups, "entry type"
            )
    except CddlParsingError as e:
        print(format_parsing_error(e))
        sys.exit(1)
    return cddl_res.my_types[args.entry_type]


def read_data(args, cddl, canonical=False):
    _, in_file_ext = path.splitext(args.input)
    in_file_format = args.input_as or in_file_ext.strip(".")
    try:
        if in_file_format in ["yaml", "yml"]:
            f = sys.stdin if args.input == "-" else open(args.input, "r", encoding="utf-8")
            cbor_str = cddl.from_yaml(f.read(), yaml_compat=args.yaml_compatibility, canonical=canonical)
        elif in_file_format == "json":
            f = sys.stdin if args.input == "-" else open(args.input, "r", encoding="utf-8")
            cbor_str = cddl.from_json(f.read(), yaml_compat=args.yaml_compatibility, canonical=canonical)
        else:  # CBOR or CBORHEX
            if in_file_format == "cborhex":
                f = sys.stdin if args.input == "-" else open(args.input, "r", encoding="utf-8")
                cbor_str = bytes.fromhex(f.read().replace("\n", ""))
            else:
                f = sys.stdin.buffer if args.input == "-" else open(args.input, "rb")
                cbor_str = f.read()

            cddl.validate_str(cbor_str)
            if canonical:
                cbor_str = cddl.str_to_canonical(cbor_str)
                cddl.validate_str(cbor_str)
    except CddlValidationError as e:
        print(f"Data does not conform to the CDDL: {e.detail or e}", file=sys.stderr)
        sys.exit(1)
    except (CBORDecodeError, YAMLError, ValueError) as e:
        # The input data is not valid data at all, e.g. truncated CBOR, or invalid YAML/JSON/hex.
        # ValueError includes JSONDecodeError and UnicodeDecodeError.
        print(f"Invalid input data: {e}", file=sys.stderr)
        sys.exit(1)

    return cbor_str


def write_data(args, cddl, cbor_str):
    _, out_file_ext = path.splitext(args.output)
    out_file_format = args.output_as or out_file_ext.strip(".")
    if out_file_format in ["yaml", "yml"]:
        f = sys.stdout if args.output == "-" else open(args.output, "w", encoding="utf-8")
        f.write(cddl.str_to_yaml(cbor_str, yaml_compat=args.yaml_compatibility))
    elif out_file_format == "json":
        f = sys.stdout if args.output == "-" else open(args.output, "w", encoding="utf-8")
        f.write(cddl.str_to_json(cbor_str, yaml_compat=args.yaml_compatibility))
    elif out_file_format in ["c", "h", "c_code"]:
        f = sys.stdout if args.output == "-" else open(args.output, "w", encoding="utf-8")
        assert args.c_code_var_name is not None, "Must specify --c-code-var-name when outputting c code."
        f.write(cddl.str_to_c_code(cbor_str, args.c_code_var_name, args.c_code_columns))
    elif out_file_format == "cborhex":
        f = sys.stdout if args.output == "-" else open(args.output, "w", encoding="utf-8")
        f.write(getrp(r"(.{1,64})").sub(r"\1\n", cbor_str.hex()))  # Add newlines every 64 chars
    else:
        f = sys.stdout.buffer if args.output == "-" else open(args.output, "wb")
        f.write(cbor_str)


def process_validate(args):
    cddl = parse_cddl(args)
    read_data(args, cddl)


def process_convert(args):
    cddl = parse_cddl(args)
    cbor_str = read_data(args, cddl, canonical=args.output_canonical)
    write_data(args, cddl, cbor_str)


def main():
    args = parse_args()
    # Print CDDL warnings as "warning: <message>". By default, each one is printed once.
    formatwarning = warnings.formatwarning
    warnings.formatwarning = lambda msg, category, *args, **kwargs: (
        f"warning: {msg}\n" if category is CddlWarning else formatwarning(msg, category, *args, **kwargs)
    )
    args.process(args)


if __name__ == "__main__":
    main()
