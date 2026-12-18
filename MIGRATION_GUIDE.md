# zcbor v. 0.9.99


* `from_cddl()` and `__init__()` now takes only keyword-only arguments.
  Positional arguments to any constructor or `from_cddl()` function must now be made into keyword arguments.
  Arguments have not changed otherwise.
  This was done to avoid ambiguity to do with positional arguments, and generally simplify passing arguments around inside zcbor.

* `from_cddl()` now includes the CDDL prelude by default, like the CLI.
  If you append zcbor/prelude.cddl to your CDDL yourself, remove that or pass `prelude=False`.
  If your CDDL defines types with the same names as types in the prelude, pass `prelude=False` (otherwise you get an error that says so).

* CDDL parsing has been refactored, and the precedence rules of the CDDL spec are now more closely followed.
  This means that zcbor might e.g. apply labels to a different level of abstraction than it did previously.
  If you have problems, try adding parentheses to clarify the intention of the CDDL.

* A known value (literal or `.eq`) that doesn't satisfy its `.size` or value bounds is now an error, e.g. `tstr .size (2..3) .eq "a"`, which 0.9.1 accepted.
  Remove or correct the conflicting control operator.

* Integers above 0xffffffffffffffff (UINT64_MAX) or below -0x10000000000000000 are now errors, since CBOR can't encode them.
  0.9.x accepted some of them, e.g. `uint .le 0x10000000000000000`.

* A `.bits` control group that has a bit number above 63, or gives two labels the same bit number, e.g. `&(a: 64)` or `&(a: 0, b: 0)`, is now an error, which 0.9.x accepted.
  A uint only has bits 0 to 63, and for a higher bit number the generated code used a shift that is undefined in C.
  With a repeated bit number, the wrong bits were allowed: the generated code numbered the labels 0, 1, 2, ... in its enum instead of using their bit numbers, and Python validation rejected the repeated bit and allowed a different bit instead.
  Remove the extra labels, or give each label its own bit number from 0 to 63.

* Python validation (`DataTranslator`, `zcbor validate` and `zcbor convert`) now counts `tstr .size` in UTF-8 bytes, like the generated C code, so e.g. `"æ"` no longer passes `tstr .size 1`.

* `.size` with a range is no longer accepted for integers (e.g. `uint .size (1..2)`); RFC 8610 doesn't define it.
  Use a range of values instead, e.g. `0..65535`.

* `zcbor_list_end_decode()` and `zcbor_map_end_decode()` no longer consume the backup when they fail (e.g. because a definite-length list/map has elements left).
  The decoding is instead left in the same state as before the call.
  If you need to leave the list/map after a failure, e.g. so an enclosing backup can be used to restore the state, call `zcbor_list_map_end_force_decode()` after the failed call.

* With `ZCBOR_CANONICAL`, `zcbor_list_end_encode()` and `zcbor_map_end_encode()` no longer consume the backup when they fail (e.g. because the final header doesn't fit in the payload).
  The encoding is instead left in the same state as before the call, like without `ZCBOR_CANONICAL`.
  If you need to leave the list/map after a failure, call `zcbor_list_map_end_force_encode()` after the failed call.

* `zcbor_any_skip()` now fails with `ZCBOR_ERR_MAX_DEPTH` instead of skipping lists and maps that are nested more than `ZCBOR_MAX_SKIP_DEPTH` (default 8) levels deep.
  This bounds the recursion, which was previously only limited by the payload size.
  The limit also applies to `zcbor_unordered_map_search()` and `zcbor_unordered_map_end_decode()`, which skip elements internally, and to `any` in generated decoding code.
  If your data has deeper nesting in such places, define `ZCBOR_MAX_SKIP_DEPTH` to a higher value.

* [Recommended] A new macro `ZCBOR_CAST_FP` has been added for casting function pointers for use in the zcbor API.
  The macro will first check that the function pointer has one of the supported signatures.
  You are recommended to use it on any function pointer that is passed as an argument to a zcbor function.
  See the macro documentation in zcbor_common.h for more info.

* [Deprecation] In the function `zcbor_process_backup()` and the new `zcbor_process_backup_num()`, it is deprecated to use the argument `max_elem_count` with values other than `ZCBOR_MAX_ELEM_COUNT`.
  Using `ZCBOR_MAX_ELEM_COUNT` means the internal check on the `max_elem_count` has no effect, and the argument (and check) may be removed altogether in later releases.

* The fragmented payload API has been completely redesigned to accomodate adding the encoding counterpart.
  The docs have been updated and there's a new section in the README to explain the functionality.

  * You must now define ZCBOR_FRAGMENTS to access the API
  * `zcbor_*str_decode_fragment()` has been renamed to `zcbor_*str_fragments_start_decode()`
  * After calling `zcbor_*str_fragments_start_decode()`, you must now retrieve the first fragment manually with `zcbor_str_fragment_decode()`, instead of via an argument.
  * `zcbor_next_fragment()` and `zcbor_bstr_next_fragment()` have merged and is now called `zcbor_str_fragment_decode()`.
    It does not take a `prev_fragment` argument, instead, this state is kept internally in the state struct.
  * `zcbor_bstr_start_decode_fragment()` has been renamed to `zcbor_cbor_bstr_fragments_start_decode()` and does not return a fragment.
    To retrieve fragments when decoding a CBOR-encoded bstr, use `zcbor_str_fragment_decode()`

* Code generation:

  * Tags above 0xffffffff (UINT32_MAX), integers below -0x8000000000000000 (INT64_MIN), and `int` values above 0x7fffffffffffffff (INT64_MAX) are now errors when generating code.
    A range bound beyond these limits is an error only if the range has no values within them, e.g. `int .ge 0x8000000000000000`.
    Integer ranges with no possible value at all (e.g. `uint .lt 0` or `int .ge 10 .le 5`) instead get a warning and match nothing.
    0.9.x generated code that truncated such values or checked them wrongly.
    For `int` values between INT64_MAX and UINT64_MAX, use `uint` instead (e.g. `uint .ge 0x8000000000000000`).
    Generated code can't handle the other values, so remove them from the CDDL.
    Note that code generation checks only the types it generates code for.

  * Some union choice enum values can change, because of a bug fix:

    * Unions whose members start with an integer key or value are no longer decoded through that integer when a member, or its first element, is optional or repeated (e.g. `{? (1 => uint) // (2 => bool)}`).
      Such unions were mis-decoded before.
      The enum values then no longer equal those integers, so use the enum names instead of the integer values.

  * Nested tags like `#6.6(#6.7(uint))` are now encoded and expected in CDDL order, outermost first (`6(7(x))`). Previously, the generated code used the reverse order for both encoding and decoding.
    So code generated by this version and by earlier versions can't decode each other's data. Decoding usually fails with `ZCBOR_ERR_WRONG_VALUE`.
    `zcbor validate` now checks the order too.
    Regenerate the code on both ends together.

  * Optional and repeated tagged primitives like `[* #6.6(uint)]` are now encoded with their tags, and decoded only with them. Previously, the generated code left the tags out for both encoding and decoding.
    So when the element is present, code generated by this version and by earlier versions can't decode each other's data, because the tag is missing or unexpected. A repetition with a minimum count, like `+ #6.6(uint)`, then fails with `ZCBOR_ERR_ITERATIONS`. Otherwise the element is taken as absent, and decoding usually fails at the next element or at the end of the list or map.
    Data without the element (`_present` false, or `_count` 0 when encoding) is encoded as before, so it still decodes.
    Regenerate the code on both ends together.

  * The contents of a `bstr .cbor` of a tagged entry type, e.g. `bstr .cbor #6.5(Foo)` with `Foo` an entry type, are now decoded and encoded like other contents, so the tag is checked.
    Previously, only the bstr was decoded and encoded, as for `bstr .cbor Foo`, and the tag wasn't checked.
    The struct can get a `_cbor` member for the contents. When encoding, a bstr given in the bstr member is still used as is.
    If `Foo` contains itself through such a `bstr .cbor`, code generation now fails.
    To leave the contents undecoded, define `Foo_Tagged = #6.5(Foo)`, make it an entry type too, and use `bstr .cbor Foo_Tagged`.

  * A quantified group whose only member is quantified, e.g. `[? (2*3 uint)]`, is no longer flattened into its member with a combined count when that would allow counts the CDDL doesn't.
    The group now keeps its own level in the generated struct.

  * A reference to a group with an exact count of a fixed value, e.g. `[P]` with `P = (2*2 5)`, is now encoded and decoded with all its items (`5, 5`). Previously, the generated code used only one item, for both encoding and decoding.
    So code generated by this version and by earlier versions can't decode each other's data.
    Regenerate the code on both ends together.

  * Integers whose values are known to be within 8 or 16 bits now use the corresponding integer types (`uint8_t`/`int8_t`/`uint16_t`/`int16_t`) instead of larger types.
    In certain specific cases, the type of an argument to a `cbor_decode_*` or `cbor_encode_*` can change when regenerating the code, requiring changes in your non-generated code.
    More commonly, struct members will change to use smaller int types.

  * Certain CDDL expressions with double quantifiers and parentheses (single-member groups) would previously be generated with a maximum count of default-max-qty^n (where n is the number of nested quantifiers). This has now been changed to always be default-max-qty.
    Example: `foo = +(+bar)`
    With default-max-qty of 3, the above would previously have a max count of 9, but is now 3.

  * The naming logic has been somewhat refactored. Regenerate if needed.
    E.g. the application of '_r' to type names has been changed.

  * Names of unlabeled integer ranges no longer contain sizes, e.g. `uint0_16` (for `0..300`) and `nint0` (for `-10..-5`) are now `uint` and `nint`.
    Such a name can then collide with another unlabeled element of the same type in the same struct, e.g. in `[0..300, uint]`; add labels if needed.

  * Some C types have now lost a level of abstraction, when that abstraction was unneccessary (single member struct).
    In particular, map entries whose key is a literal no longer get a wrapping struct of their own.
    Such members are now declared directly in the parent struct, removing one level of nesting from the access path.
    Example: for `Upload = {? "image" => uint}`, `result.Upload_image.Upload_image` becomes `result.Upload_image`.


# zcbor v. 0.9.0

* `zcbor_simple_*()` functions have been removed to avoid confusion about their use.
  They are still in the C file because they are used by other functions.
  Instead, use the specific functions for the currently supported simple values, i.e.
  `zcbor_bool_*()`, `zcbor_nil_*()`, and `zcbor_undefined_*()`.
  If a removed variant is strictly needed, add your own forward declaration in your code.

* Code generation naming:

  * More C keywords are now capitalized to avoid naming collision.
    You might have to capitalize some instances if your code was generated to have those names.

  * A fix was made to the naming of bstr elements with a .size specifier, which might mean that these elements change name in your code when you regenerate.


# zcbor v. 0.8.0

(copied after the fact from [Zephyr 3.6.0 migration guide](https://github.com/zephyrproject-rtos/zephyr/blob/v3.6.0/doc/releases/migration-guide-3.6.rst))

* If you have zcbor-generated code that relies on the zcbor libraries through Zephyr, you must
  regenerate the files using zcbor 0.8.1. Note that the names of generated types and members has
  been overhauled, so the code using the generated code must likely be changed.
  For example:

  * Leading single underscores and all double underscores are largely gone,
  * Names sometimes gain suffixes like ``_m`` or ``_l`` for disambiguation.
  * All enum (choice) names have now gained a ``_c`` suffix, so the enum name no longer matches
    the corresponding member name exactly (because this broke C++ namespace rules).

* The function `zcbor_new_state`, `zcbor_new_decode_state` and the macro
  `ZCBOR_STATE_D` have gained new parameters related to decoding of unordered maps.
  Unless you are using that new functionality, these can all be set to NULL or 0.

* The functions `zcbor_bstr_put_term` and `zcbor_tstr_put_term` have gained a new
  parameter ``maxlen``, referring to the maximum length of the parameter ``str``.
  This parameter is passed directly to `strnlen` under the hood.

* The function `zcbor_tag_encode` has been renamed to `zcbor_tag_put`.

* Printing has been changed significantly, e.g. `zcbor_print` is now called
  `zcbor_log`, and `zcbor_trace` with no parameters is gone, and in its place are
  `zcbor_trace_file` and `zcbor_trace`, both of which take a ``state`` parameter.
