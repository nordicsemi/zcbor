#!/usr/bin/env python3
#
# Copyright (c) 2021 Nordic Semiconductor ASA
#
# SPDX-License-Identifier: Apache-2.0

from unittest import TestCase, main
from subprocess import Popen, PIPE
from regex import sub, search, escape, compile, S
from pathlib import Path
from ecdsa import VerifyingKey
from hashlib import sha256
import cbor2
from sys import exit, executable
from yaml import safe_load, safe_dump
from tempfile import mkdtemp, NamedTemporaryFile
from shutil import rmtree
from os import linesep, environ
import warnings
from contextlib import redirect_stdout
from io import StringIO

try:
    import zcbor
except ImportError:
    print("""
The zcbor package must be installed to run these tests.
During development, install with `pip3 install -e .` to install in a way
that picks up changes in the files without having to reinstall.
""")
    exit(1)


p_root = Path(__file__).absolute().parents[2]
p_tests = Path(p_root, "tests")
p_cases = Path(p_tests, "cases")
p_manifest12 = Path(p_cases, "manifest12.cddl")
p_manifest14 = Path(p_cases, "manifest14.cddl")
p_manifest16 = Path(p_cases, "manifest16.cddl")
p_manifest20 = Path(p_cases, "manifest20.cddl")
p_test_vectors12 = tuple(Path(p_cases, f"manifest12_example{i}.cborhex") for i in range(6))
p_test_vectors14 = tuple(Path(p_cases, f"manifest14_example{i}.cborhex") for i in range(6))
p_test_vectors16 = tuple(
    Path(p_cases, f"manifest14_example{i}.cborhex") for i in range(6)
)  # Identical to manifest14.
p_test_vectors20 = tuple(Path(p_cases, f"manifest20_example{i}.cborhex") for i in range(6))
p_optional = Path(p_cases, "optional.cddl")
p_corner_cases = Path(p_cases, "corner_cases.cddl")
p_unordered_map = Path(p_cases, "unordered_map.cddl")
p_cose = Path(p_cases, "cose.cddl")
p_manifest14_priv = Path(p_cases, "manifest14.priv")
p_manifest14_pub = Path(p_cases, "manifest14.pub")
p_map_bstr_cddl = Path(p_cases, "map_bstr.cddl")
p_map_bstr_yaml = Path(p_cases, "map_bstr.yaml")
p_yaml_compat_cddl = Path(p_cases, "yaml_compatibility.cddl")
p_yaml_compat_yaml = Path(p_cases, "yaml_compatibility.yaml")
p_yaml_float_compat_cddl = Path(p_cases, "yaml_float_compatibility.cddl")
p_yaml_float_compat_yaml = Path(p_cases, "yaml_float_compatibility.yaml")
p_pet_cddl = Path(p_cases, "pet.cddl")
p_README = Path(p_root, "README.md")
p_prelude = Path(p_root, "zcbor", "prelude.cddl")
p_VERSION = Path(p_root, "zcbor", "VERSION")


class TestManifest(TestCase):
    """Class for testing examples against CDDL for various versions of the SUIT manifest spec."""

    entry_type = "SUIT_Envelope_Tagged"

    def decode_file(self, data_path, *cddl_paths):
        data = bytes.fromhex(data_path.read_text(encoding="utf-8").replace("\n", ""))
        self.decode_string(data, *cddl_paths)

    def decode_string(self, data_string, *cddl_paths):
        cddl_str = " ".join((Path(p).read_text(encoding="utf-8") for p in cddl_paths))
        self.my_types = zcbor.DataTranslator.from_cddl(cddl_string=cddl_str, default_max_qty=16).my_types
        cddl = self.my_types[self.entry_type]
        self.decoded = cddl.decode_str(data_string)


class TestManifest12(TestManifest):
    """The manifest12 examples are untagged, so they are SUIT_Envelope, not SUIT_Envelope_Tagged."""

    entry_type = "SUIT_Envelope"


class TestEx0Manifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors12[0], p_manifest12)

    def test_manifest_digest(self):
        self.assertEqual(
            bytes.fromhex("5c097ef64bf3bb9b494e71e1f2418eef8d466cc902f639a855ec9af3e9eddb99"),
            self.decoded.suit_authentication_wrapper.SUIT_Digest_bstr.suit_digest_bytes,
        )

    def test_signature(self):
        self.assertEqual(
            1,
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0]
            .COSE_Sign1_Tagged_m.protected.uintint[0]
            .uintint_key,
        )
        self.assertEqual(
            -7,
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0]
            .COSE_Sign1_Tagged_m.protected.uintint[0]
            .uintint,
        )
        self.assertEqual(
            bytes.fromhex(
                "a19fd1f23b17beed321cece7423dfb48c457b8f1f6ac83577a3c10c6773f6f3a7902376b59540920b6c5f57bac5fc8543d8f5d3d974faa2e6d03daa534b443a7"
            ),
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[
                0
            ].COSE_Sign1_Tagged_m.signature,
        )

    def test_validate_run(self):
        self.assertEqual(
            "suit_condition_image_match_m_l",
            self.decoded.suit_manifest.SUIT_Unseverable_Members.suit_validate[0]
            .suit_validate.union[0]
            .SUIT_Condition_m.union_choice,
        )
        self.assertEqual(
            "suit_directive_run_m_l",
            self.decoded.suit_manifest.SUIT_Unseverable_Members.suit_run[0]
            .suit_run.union[0]
            .SUIT_Directive_m.union_choice,
        )

    def test_image_size(self):
        self.assertEqual(
            34768,
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[0]
            .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[3]
            .suit_parameter_image_size,
        )


class TestEx0InvManifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def test_duplicate_type(self):
        with self.assertRaises(zcbor.CddlParsingError, msg="Duplicate CDDL type found"):
            self.decode_file(p_test_vectors12[0], p_manifest12, p_manifest12)


class TestEx1Manifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors12[1], p_manifest12)

    def test_components(self):
        self.assertEqual([b"\x00"], self.decoded.suit_manifest.suit_common.suit_components[0][0].bstr)

    def test_uri(self):
        self.assertEqual(
            "http://example.com/file.bin",
            self.decoded.suit_manifest.SUIT_Severable_Manifest_Members.suit_install[0]
            .suit_install.union[0]
            .SUIT_Directive_m.suit_directive_set_parameters_m_l.map[0]
            .suit_parameter_uri,
        )


class TestEx2Manifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors12[2], p_manifest12)

    def test_severed_uri(self):
        self.assertEqual(
            "http://example.com/very/long/path/to/file/file.bin",
            self.decoded.SUIT_Severable_Manifest_Members.suit_install[0]
            .suit_install.union[0]
            .SUIT_Directive_m.suit_directive_set_parameters_m_l.map[0]
            .suit_parameter_uri,
        )

    def test_severed_text(self):
        self.assertIn(
            "Example 2",
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[
                0
            ].suit_text.SUIT_Text_Keys.suit_text_manifest_description[0],
        )
        self.assertEqual(
            [b"\x00"],
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[0]
            .suit_text.SUIT_Component_Identifier[0]
            .SUIT_Component_Identifier_key.bstr,
        )
        self.assertEqual(
            "arm.com",
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[0]
            .suit_text.SUIT_Component_Identifier[0]
            .SUIT_Component_Identifier.SUIT_Text_Component_Keys.suit_text_vendor_domain[0],
        )
        self.assertEqual(
            "This component is a demonstration. The digest is a sample pattern, not a real one.",
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[0]
            .suit_text.SUIT_Component_Identifier[0]
            .SUIT_Component_Identifier.SUIT_Text_Component_Keys.suit_text_component_description[0],
        )


class TestEx3Manifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors12[3], p_manifest12)

    def test_A_B_offset(self):
        self.assertEqual(
            33792,
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[1]
            .SUIT_Common_Commands_m.suit_directive_try_each_m_l.SUIT_Directive_Try_Each_Argument_m.SUIT_Command_Sequence_bstr[
                0
            ]
            .union[0]
            .SUIT_Directive_m.suit_directive_override_parameters_m_l.map[0]
            .suit_parameter_component_offset,
        )
        self.assertEqual(
            541696,
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[1]
            .SUIT_Common_Commands_m.suit_directive_try_each_m_l.SUIT_Directive_Try_Each_Argument_m.SUIT_Command_Sequence_bstr[
                1
            ]
            .union[0]
            .SUIT_Directive_m.suit_directive_override_parameters_m_l.map[0]
            .suit_parameter_component_offset,
        )


class TestEx4Manifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors12[4], p_manifest12)

    def test_load_decompress(self):
        self.assertEqual(
            0,
            self.decoded.suit_manifest.SUIT_Unseverable_Members.suit_load[0]
            .suit_load.union[1]
            .SUIT_Directive_m.suit_directive_set_parameters_m_l.map[3]
            .suit_parameter_source_component,
        )
        self.assertEqual(
            "SUIT_Compression_Algorithm_zlib_m",
            self.decoded.suit_manifest.SUIT_Unseverable_Members.suit_load[0]
            .suit_load.union[1]
            .SUIT_Directive_m.suit_directive_set_parameters_m_l.map[2]
            .suit_parameter_compression_info.suit_compression_algorithm,
        )


class TestEx5Manifest12(TestManifest12):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors12[5], p_manifest12)

    def test_two_image_match(self):
        self.assertEqual(
            "suit_condition_image_match_m_l",
            self.decoded.suit_manifest.SUIT_Severable_Manifest_Members.suit_install[0]
            .suit_install.union[3]
            .SUIT_Condition_m.union_choice,
        )
        self.assertEqual(
            "suit_condition_image_match_m_l",
            self.decoded.suit_manifest.SUIT_Severable_Manifest_Members.suit_install[0]
            .suit_install.union[7]
            .SUIT_Condition_m.union_choice,
        )


def dumps(obj):
    return cbor2.dumps(obj, canonical=True)


def loads(string):
    return cbor2.loads(string)


def make_mutable(obj):
    """Convert cbor2 6.x immutable types to mutable equivalents.

    cbor2 6.x returns frozendict and tuple for maps and arrays inside tagged
    structures. This wrapper converts them back to dict and list so the decoded
    objects can be mutated (needed by tests that modify and re-encode CBOR).
    """
    if isinstance(obj, cbor2.CBORTag):
        return cbor2.CBORTag(obj.tag, make_mutable(obj.value))
    elif isinstance(obj, (dict, zcbor.zfrozendict)):
        return {k: make_mutable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [make_mutable(v) for v in obj]
    return obj


def mutable_loads(string):
    return make_mutable(loads(string))


class TestEx0Manifest14(TestManifest):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.key = VerifyingKey.from_pem(p_manifest14_pub.read_text(encoding="utf-8"))

    def do_test_authentication(self):
        self.assertEqual(
            "COSE_Sign1_Tagged_m",
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0].union_choice,
        )
        self.assertEqual(
            -7,
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0]
            .COSE_Sign1_Tagged_m.Headers_m.protected.header_map_bstr.Generic_Headers.uint1union[0]
            .int,
        )

        manifest_signature = self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[
            0
        ].COSE_Sign1_Tagged_m.signature
        signature_header = self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[
            0
        ].COSE_Sign1_Tagged_m.Headers_m.protected.header_map_bstr_bstr
        manifest_suit_digest = self.decoded.suit_authentication_wrapper.SUIT_Digest_bstr_bstr

        sig_struct = dumps(["Signature1", signature_header, b"", manifest_suit_digest])

        self.key.verify(manifest_signature, sig_struct, hashfunc=sha256)

    def test_auth_0(self):
        self.decode_file(p_test_vectors14[0], p_manifest14, p_cose)
        self.do_test_authentication()

    def test_auth_1(self):
        self.decode_file(p_test_vectors14[1], p_manifest14, p_cose)
        self.do_test_authentication()

    def test_auth_2(self):
        self.decode_file(p_test_vectors14[2], p_manifest14, p_cose)
        self.do_test_authentication()

    def test_auth_3(self):
        self.decode_file(p_test_vectors14[3], p_manifest14, p_cose)
        self.do_test_authentication()

    def test_auth_4(self):
        self.decode_file(p_test_vectors14[4], p_manifest14, p_cose)
        self.do_test_authentication()

    def test_auth_5(self):
        self.decode_file(p_test_vectors14[5], p_manifest14, p_cose)
        self.do_test_authentication()


class TestEx1Manifest14(TestManifest):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors14[1], p_manifest14, p_cose)
        self.manifest_digest = bytes.fromhex(
            "60c61d6eb7a1aaeddc49ce8157a55cff0821537eeee77a4ded44155b03045132"
        )

    def test_structure(self):
        self.assertEqual(
            "COSE_Sign1_Tagged_m",
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0].union_choice,
        )
        self.assertEqual(
            -7,
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0]
            .COSE_Sign1_Tagged_m.Headers_m.protected.header_map_bstr.Generic_Headers.uint1union[0]
            .int,
        )
        self.assertEqual(
            self.manifest_digest,
            self.decoded.suit_authentication_wrapper.SUIT_Digest_bstr.suit_digest_bytes,
        )
        self.assertEqual(1, self.decoded.suit_manifest.suit_manifest_sequence_number)
        self.assertEqual(
            bytes.fromhex("fa6b4a53d5ad5fdfbe9de663e4d41ffe"),
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[0]
            .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[0]
            .suit_parameter_vendor_identifier.RFC4122_UUID_m,
        )
        self.assertEqual(
            bytes.fromhex("1492af1425695e48bf429b2d51f2ab45"),
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[0]
            .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[1]
            .suit_parameter_class_identifier,
        )
        self.assertEqual(
            bytes.fromhex("00112233445566778899aabbccddeeff0123456789abcdeffedcba9876543210"),
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[0]
            .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[2]
            .suit_parameter_image_digest.suit_digest_bytes,
        )
        self.assertEqual(
            "cose_alg_sha_256_m",
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[0]
            .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[2]
            .suit_parameter_image_digest.suit_digest_algorithm_id.union_choice,
        )
        self.assertEqual(
            34768,
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[0]
            .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[3]
            .suit_parameter_image_size,
        )
        self.assertEqual(
            4,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
                .suit_common_sequence.union[0]
                .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map
            ),
        )
        self.assertEqual(
            15,
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[1]
            .SUIT_Condition_m.suit_condition_vendor_identifier_m_l.SUIT_Rep_Policy_m,
        )
        self.assertEqual(
            15,
            self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
            .suit_common_sequence.union[2]
            .SUIT_Condition_m.suit_condition_class_identifier_m_l.SUIT_Rep_Policy_m,
        )
        self.assertEqual(
            3,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[0].suit_common_sequence.union
            ),
        )
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[
                    0
                ].suit_common_sequence.union[0]
            ),
        )
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
                .suit_common_sequence.union[0]
                .SUIT_Common_Commands_m
            ),
        )
        self.assertEqual(
            1,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
                .suit_common_sequence.union[0]
                .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l
            ),
        )
        self.assertEqual(
            4,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
                .suit_common_sequence.union[0]
                .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map
            ),
        )
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.suit_common.suit_common_sequence[0]
                .suit_common_sequence.union[0]
                .SUIT_Common_Commands_m.suit_directive_override_parameters_m_l.map[0]
            ),
        )

    def test_cbor_pen(self):
        data = bytes.fromhex(p_test_vectors14[1].read_text(encoding="utf-8").replace("\n", ""))
        struct = mutable_loads(data)
        struct2 = loads(struct.value[3])  # manifest
        struct3 = loads(struct2[3])  # common sequence
        struct4 = loads(struct3[4])  # override params
        self.assertEqual(struct4[0], 20)
        self.assertTrue(isinstance(struct4[1][1], bytes))
        struct4[1][1] = cbor2.CBORTag(112, struct4[1][1])  # Add the tag for cbor-pen
        struct3[4] = dumps(struct4)
        struct2[3] = dumps(struct3)
        struct.value[3] = dumps(struct2)
        data = dumps(struct)
        self.decode_string(data, p_manifest14, p_cose)


class TestEx1InvManifest14(TestManifest):
    def test_inv0(self):
        data = bytes.fromhex(p_test_vectors14[1].read_text(encoding="utf-8").replace("\n", ""))
        struct = mutable_loads(data)
        struct2 = loads(struct.value[2])  # authentication
        struct3 = cbor2.CBORTag(99999, loads(struct2[1]).value)  # invalid tag for COSE_Sign1
        struct2[1] = dumps(struct3)
        struct.value[2] = dumps(struct2)
        data = dumps(struct)
        try:
            self.decode_string(data, p_manifest14, p_cose)
        except zcbor.CddlValidationError as e:
            return
        else:
            assert False, "Should have failed validation"

    def test_inv1(self):
        data = bytes.fromhex(p_test_vectors14[1].read_text(encoding="utf-8").replace("\n", ""))
        struct = mutable_loads(data)
        struct2 = loads(struct.value[3])  # manifest
        struct2[1] += 1  # invalid manifest version
        struct.value[3] = dumps(struct2)
        data = dumps(struct)
        try:
            self.decode_string(data, p_manifest14, p_cose)
        except zcbor.CddlValidationError as e:
            return
        else:
            assert False, "Should have failed validation"

    def test_inv2(self):
        data = bytes.fromhex(p_test_vectors14[1].read_text(encoding="utf-8").replace("\n", ""))
        struct = mutable_loads(data)
        struct.value[23] = b""  # Invalid integrated payload key
        data = dumps(struct)
        try:
            self.decode_string(data, p_manifest14, p_cose)
        except (zcbor.CddlValidationError, cbor2.CBORDecodeEOF) as e:
            return
        except:
            raise
        else:
            assert False, "Should have failed validation"

    def test_inv3(self):
        data = bytes.fromhex(p_test_vectors14[1].read_text(encoding="utf-8").replace("\n", ""))
        struct = mutable_loads(data)
        struct2 = loads(struct.value[3])  # manifest
        struct3 = loads(struct2[3])  # common sequence
        struct4 = loads(struct3[4])  # override params
        self.assertEqual(struct4[0], 20)
        self.assertTrue(isinstance(struct4[1][1], bytes))
        struct4[1][1] += b"x"  # vendor ID: wrong length
        struct3[4] = dumps(struct4)
        struct2[3] = dumps(struct3)
        struct.value[3] = dumps(struct2)
        data = dumps(struct)
        try:
            self.decode_string(data, p_manifest14, p_cose)
        except zcbor.CddlValidationError as e:
            return
        else:
            assert False, "Should have failed validation"


class TestEx2Manifest14(TestManifest):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors14[2], p_manifest14, p_cose)

    def test_text(self):
        self.assertEqual(
            bytes.fromhex("2bfc4d0cc6680be7dd9f5ca30aa2bb5d1998145de33d54101b80e2ca49faf918"),
            self.decoded.suit_manifest.SUIT_Severable_Members_Choice.suit_text[
                0
            ].SUIT_Digest_m.suit_digest_bytes,
        )
        self.assertEqual(
            bytes.fromhex("2bfc4d0cc6680be7dd9f5ca30aa2bb5d1998145de33d54101b80e2ca49faf918"),
            sha256(
                dumps(self.decoded.SUIT_Severable_Manifest_Members.suit_text[0].suit_text_bstr)
            ).digest(),
        )
        self.assertEqual(
            "arm.com",
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[0]
            .suit_text.SUIT_Component_Identifier[0]
            .SUIT_Component_Identifier.SUIT_Text_Component_Keys.suit_text_vendor_domain[0],
        )
        self.assertEqual(
            "This component is a demonstration. The digest is a sample pattern, not a real one.",
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[0]
            .suit_text.SUIT_Component_Identifier[0]
            .SUIT_Component_Identifier.SUIT_Text_Component_Keys.suit_text_component_description[0],
        )

        # Check manifest description. The concatenation and .replace() call are there to add
        # trailing whitespace to all blank lines except the first.
        # This is done in this way to avoid editors automatically removing the whitespace.
        self.assertEqual(
            """## Example 2: Simultaneous Download, Installation, Secure Boot, Severed Fields
"""
            + """
    This example covers the following templates:

    * Compatibility Check ({{template-compatibility-check}})
    * Secure Boot ({{template-secure-boot}})
    * Firmware Download ({{firmware-download-template}})

    This example also demonstrates severable elements ({{ovr-severable}}), and text ({{manifest-digest-text}}).""".replace(
                "\n\n", "\n    \n"
            ),
            self.decoded.SUIT_Severable_Manifest_Members.suit_text[
                0
            ].suit_text.SUIT_Text_Keys.suit_text_manifest_description[0],
        )


class TestEx3Manifest14(TestManifest):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors14[3], p_manifest14, p_cose)
        self.slots = (33792, 541696)

    def test_try_each(self):
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.SUIT_Severable_Members_Choice.suit_install[0]
                .SUIT_Command_Sequence_bstr.union[0]
                .SUIT_Directive_m.suit_directive_try_each_m_l.SUIT_Directive_Try_Each_Argument_m.SUIT_Command_Sequence_bstr
            ),
        )
        self.assertEqual(
            self.slots[0],
            self.decoded.suit_manifest.SUIT_Severable_Members_Choice.suit_install[0]
            .SUIT_Command_Sequence_bstr.union[0]
            .SUIT_Directive_m.suit_directive_try_each_m_l.SUIT_Directive_Try_Each_Argument_m.SUIT_Command_Sequence_bstr[
                0
            ]
            .union[0]
            .SUIT_Directive_m.suit_directive_override_parameters_m_l.map[0]
            .suit_parameter_component_slot,
        )
        self.assertEqual(
            self.slots[1],
            self.decoded.suit_manifest.SUIT_Severable_Members_Choice.suit_install[0]
            .SUIT_Command_Sequence_bstr.union[0]
            .SUIT_Directive_m.suit_directive_try_each_m_l.SUIT_Directive_Try_Each_Argument_m.SUIT_Command_Sequence_bstr[
                1
            ]
            .union[0]
            .SUIT_Directive_m.suit_directive_override_parameters_m_l.map[0]
            .suit_parameter_component_slot,
        )


class TestEx4Manifest14(TestManifest):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors14[4], p_manifest14, p_cose)

    def test_components(self):
        self.assertEqual(3, len(self.decoded.suit_manifest.suit_common.suit_components[0]))
        self.assertEqual(b"\x00", self.decoded.suit_manifest.suit_common.suit_components[0][0].bstr[0])
        self.assertEqual(b"\x02", self.decoded.suit_manifest.suit_common.suit_components[0][1].bstr[0])
        self.assertEqual(b"\x01", self.decoded.suit_manifest.suit_common.suit_components[0][2].bstr[0])


class TestEx5Manifest14(TestManifest):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors14[5], p_manifest14, p_cose)

    def test_validate(self):
        self.assertEqual(
            4,
            len(
                self.decoded.suit_manifest.SUIT_Unseverable_Members.suit_validate[0].suit_validate.union
            ),
        )
        self.assertEqual(
            15,
            self.decoded.suit_manifest.SUIT_Unseverable_Members.suit_validate[0]
            .suit_validate.union[1]
            .SUIT_Condition_m.suit_condition_image_match_m_l.SUIT_Rep_Policy_m,
        )


class TestEx5InvManifest14(TestManifest):
    def test_invalid_rep_policy(self):
        data = bytes.fromhex(p_test_vectors14[5].read_text(encoding="utf-8").replace("\n", ""))
        struct = mutable_loads(data)
        struct2 = loads(struct.value[3])  # manifest
        struct3 = loads(struct2[10])  # suit_validate
        struct3[3] += 16  # invalid Rep_Policy
        struct2[10] = dumps(struct3)
        struct.value[3] = dumps(struct2)
        data = dumps(struct)
        try:
            self.decode_string(data, p_manifest14, p_cose)
        except zcbor.CddlValidationError as e:
            return
        else:
            assert False, "Should have failed validation"


class TestEx0Manifest16(TestEx0Manifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[0], p_manifest16, p_cose)


class TestEx1Manifest16(TestEx1Manifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[1], p_manifest16, p_cose)


class TestEx1InvManifest16(TestEx1InvManifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[1], p_manifest16, p_cose)


class TestEx2Manifest16(TestEx2Manifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[2], p_manifest16, p_cose)


class TestEx3Manifest16(TestEx3Manifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[3], p_manifest16, p_cose)


# Comment out because example 4 uses compression which is unsupported in manifest16
# class TestEx4Manifest16(TestEx4Manifest14):
#     def __init__(self, *args, **kwargs):
#         super().__init__(*args, **kwargs)
#         self.decode_file(p_test_vectors16[4], p_manifest16, p_cose)


class TestEx5Manifest16(TestEx5Manifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[5], p_manifest16, p_cose)


class TestEx5InvManifest16(TestEx5InvManifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors16[5], p_manifest16, p_cose)


class TestEx0Manifest20(TestEx0Manifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[0], p_manifest20, p_cose)


class TestEx1Manifest20(TestEx1Manifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[1], p_manifest20, p_cose)
        self.manifest_digest = bytes.fromhex(
            "ef14b7091e8adae8aa3bb6fca1d64fb37e19dcf8b35714cfdddc5968c80ff50e"
        )

    def test_structure(self):
        self.assertEqual(
            "COSE_Sign1_Tagged_m",
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0].union_choice,
        )
        self.assertEqual(
            -7,
            self.decoded.suit_authentication_wrapper.SUIT_Authentication_Block_bstr[0]
            .COSE_Sign1_Tagged_m.Headers_m.protected.header_map_bstr.Generic_Headers.uint1union[0]
            .int,
        )
        self.assertEqual(
            self.manifest_digest,
            self.decoded.suit_authentication_wrapper.SUIT_Digest_bstr.suit_digest_bytes,
        )
        self.assertEqual(1, self.decoded.suit_manifest.suit_manifest_sequence_number)
        self.assertEqual(
            bytes.fromhex("fa6b4a53d5ad5fdfbe9de663e4d41ffe"),
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[0]
            .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map[0]
            .suit_parameter_vendor_identifier.RFC4122_UUID_m,
        )
        self.assertEqual(
            bytes.fromhex("1492af1425695e48bf429b2d51f2ab45"),
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[0]
            .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map[1]
            .suit_parameter_class_identifier,
        )
        self.assertEqual(
            bytes.fromhex("00112233445566778899aabbccddeeff0123456789abcdeffedcba9876543210"),
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[0]
            .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map[2]
            .suit_parameter_image_digest.suit_digest_bytes,
        )
        self.assertEqual(
            "cose_alg_sha_256_m",
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[0]
            .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map[2]
            .suit_parameter_image_digest.suit_digest_algorithm_id.union_choice,
        )
        self.assertEqual(
            34768,
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[0]
            .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map[3]
            .suit_parameter_image_size,
        )
        self.assertEqual(
            4,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
                .suit_shared_sequence.union[0]
                .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map
            ),
        )
        self.assertEqual(
            15,
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[1]
            .SUIT_Condition_m.suit_condition_vendor_identifier_m_l.SUIT_Rep_Policy_m,
        )
        self.assertEqual(
            15,
            self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
            .suit_shared_sequence.union[2]
            .SUIT_Condition_m.suit_condition_class_identifier_m_l.SUIT_Rep_Policy_m,
        )
        self.assertEqual(
            3,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[0].suit_shared_sequence.union
            ),
        )
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[
                    0
                ].suit_shared_sequence.union[0]
            ),
        )
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
                .suit_shared_sequence.union[0]
                .SUIT_Shared_Commands_m
            ),
        )
        self.assertEqual(
            1,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
                .suit_shared_sequence.union[0]
                .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l
            ),
        )
        self.assertEqual(
            4,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
                .suit_shared_sequence.union[0]
                .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map
            ),
        )
        self.assertEqual(
            2,
            len(
                self.decoded.suit_manifest.suit_common.suit_shared_sequence[0]
                .suit_shared_sequence.union[0]
                .SUIT_Shared_Commands_m.suit_directive_override_parameters_m_l.map[0]
            ),
        )


class TestEx1InvManifest20(TestEx1InvManifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[1], p_manifest20, p_cose)


class TestEx2Manifest20(TestEx2Manifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[2], p_manifest20, p_cose)


class TestEx3Manifest20(TestEx3Manifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[3], p_manifest20, p_cose)
        self.slots = (0, 1)


class TestEx4Manifest20(TestEx4Manifest14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[4], p_manifest20, p_cose)


class TestEx5Manifest20(TestEx5Manifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[5], p_manifest20, p_cose)


class TestEx5InvManifest20(TestEx5InvManifest16):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decode_file(p_test_vectors20[5], p_manifest20, p_cose)


class PopenTest(TestCase):
    def popen_test(self, args, input="", exp_retcode=0, env=None):
        call0 = Popen(args, stdin=PIPE, stdout=PIPE, stderr=PIPE, env=env)
        stdout0, stderr0 = call0.communicate(input)
        self.assertEqual(exp_retcode, call0.returncode, stderr0.decode("utf-8"))
        return stdout0, stderr0


class TempdTest(TestCase):
    def setUp(self):
        self.tempd = Path(mkdtemp())
        return super().setUp()

    def tearDown(self):
        rmtree(self.tempd)
        self.tempd = None
        return super().tearDown()


class CLI_Test(PopenTest):
    def get_std_args(self, input, cmd="convert"):
        return [
            "zcbor",
            cmd,
            "--cddl",
            str(p_manifest12),
            "--input",
            str(input),
            "-t",
            "SUIT_Envelope",  # The manifest12 examples are untagged.
            "--yaml-compatibility",
        ]


class TestCLI1(CLI_Test):
    def do_testManifest(self, n):
        self.popen_test(self.get_std_args(p_test_vectors12[n], cmd="validate"), "")
        stdout0, _ = self.popen_test(
            self.get_std_args(p_test_vectors12[n]) + ["--output", "-", "--output-as", "cbor"], ""
        )

        self.popen_test(self.get_std_args("-", cmd="validate") + ["--input-as", "cbor"], stdout0)
        stdout1, _ = self.popen_test(
            self.get_std_args("-") + ["--input-as", "cbor", "--output", "-", "--output-as", "json"],
            stdout0,
        )

        self.popen_test(self.get_std_args("-", cmd="validate") + ["--input-as", "json"], stdout1)
        stdout2, _ = self.popen_test(
            self.get_std_args("-") + ["--input-as", "json", "--output", "-", "--output-as", "yaml"],
            stdout1,
        )

        self.popen_test(self.get_std_args("-", cmd="validate") + ["--input-as", "yaml"], stdout2)
        stdout3, _ = self.popen_test(
            self.get_std_args("-") + ["--input-as", "yaml", "--output", "-", "--output-as", "cbor"],
            stdout2,
        )

        self.assertEqual(stdout0, stdout3)

        self.popen_test(self.get_std_args("-", cmd="validate") + ["--input-as", "cbor"], stdout3)
        stdout4, _ = self.popen_test(
            self.get_std_args("-") + ["--input-as", "cbor", "--output", "-", "--output-as", "cborhex"],
            stdout3,
        )

        self.popen_test(self.get_std_args("-", cmd="validate") + ["--input-as", "cborhex"], stdout4)
        stdout5, _ = self.popen_test(
            self.get_std_args("-") + ["--input-as", "cborhex", "--output", "-", "--output-as", "json"],
            stdout4,
        )

        self.assertEqual(stdout1, stdout5)

        self.maxDiff = None

        with open(p_test_vectors12[n], "r", encoding="utf-8") as f:
            self.assertEqual(sub(r"\W+", "", f.read()), sub(r"\W+", "", stdout4.decode("utf-8")))

    def test_0(self):
        self.do_testManifest(0)

    def test_1(self):
        self.do_testManifest(1)

    def test_2(self):
        self.do_testManifest(2)

    def test_3(self):
        self.do_testManifest(3)

    def test_4(self):
        self.do_testManifest(4)

    def test_5(self):
        self.do_testManifest(5)

    def test_map_bstr(self):
        stdout1, _ = self.popen_test(
            [
                "zcbor",
                "convert",
                "--cddl",
                str(p_map_bstr_cddl),
                "--input",
                str(p_map_bstr_yaml),
                "-t",
                "map",
                "--yaml-compatibility",
                "--output",
                "-",
            ],
            "",
        )
        self.assertEqual(
            dumps(
                {
                    "test": bytes.fromhex("1234abcd"),
                    "test2": cbor2.CBORTag(1234, bytes.fromhex("1a2b3c4d")),
                    ("test3",): dumps(1234),
                }
            ),
            stdout1,
        )

    def test_decode_encode(self):
        _, stderr1 = self.popen_test(
            ["zcbor", "code", "--cddl", str(p_map_bstr_cddl), "-t", "map"], "", exp_retcode=2
        )
        self.assertIn(b"error: Please specify at least one of --decode or --encode", stderr1)

    def test_output_present(self):
        args = ["zcbor", "code", "--cddl", str(p_map_bstr_cddl), "-t", "map", "-d"]
        _, stderr1 = self.popen_test(args, "", exp_retcode=2)
        self.assertIn(
            b"error: Please specify both --output-c and --output-h "
            b"unless --output-cmake is specified.",
            stderr1,
        )

        _, stderr2 = self.popen_test(args + ["--output-c", "/tmp/map.c"], "", exp_retcode=2)
        self.assertIn(
            b"error: Please specify both --output-c and --output-h "
            b"unless --output-cmake is specified.",
            stderr2,
        )


class TestFileHeader(CLI_Test, TempdTest):
    def do_test_file_header(self, from_file=False):
        file_header = """Sample

file header"""
        if from_file:
            (self.tempd / "file_header.txt").write_text(file_header, encoding="utf-8")
            file_header_input = str(self.tempd / "file_header.txt")
        else:
            file_header_input = file_header

        _, __ = self.popen_test(
            [
                "zcbor",
                "code",
                "--cddl",
                str(p_pet_cddl),
                "-t",
                "Pet",
                "--output-cmake",
                str(self.tempd / "pet.cmake"),
                "-d",
                "-e",
                "--file-header",
                (file_header_input),
                "--dq",
                "5",
            ],
            "",
        )
        exp_cmake_header = f"""#
# Sample
#
# file header
#
# Generated using zcbor version {p_VERSION.read_text(encoding="utf-8")}
# https://github.com/nordicsemi/zcbor
#""".splitlines()
        exp_c_header = f"""/*
 * Sample
 *
 * file header
 *
 * Generated using zcbor version {p_VERSION.read_text(encoding="utf-8")}
 * https://github.com/nordicsemi/zcbor
 */""".splitlines()
        self.assertEqual(
            exp_cmake_header,
            (self.tempd / "pet.cmake").read_text(encoding="utf-8").splitlines()[:8],
        )
        for p in (
            self.tempd / "src" / "pet_decode.c",
            self.tempd / "src" / "pet_encode.c",
            self.tempd / "include" / "pet_decode.h",
            self.tempd / "include" / "pet_encode.h",
            self.tempd / "include" / "pet_types.h",
        ):
            self.assertEqual(exp_c_header, p.read_text(encoding="utf-8").splitlines()[:8])

    def test_file_header(self):
        self.do_test_file_header()
        self.do_test_file_header(from_file=True)


class TestOptional(TestCase):
    def test_optional_0(self):
        with open(p_optional, "r", encoding="utf-8") as f:
            cddl_res = zcbor.DataTranslator.from_cddl(cddl_string=f.read(), default_max_qty=16)
        cddl = cddl_res.my_types["cfg"]
        test_yaml = """
            mem_config:
                - 0
                - 5"""
        decoded = cddl.decode_str_yaml(test_yaml)
        self.assertEqual(decoded.mem_config[0].READ.union_choice, "uint0")
        self.assertEqual(decoded.mem_config[0].N, [5])


class TestNestedQuantifiers(TestCase):
    """Quantifiers on parenthesized groups whose content is also quantified."""

    cddl = """
        AnyOpt = [* (? uint)]
        AnyOptMap = {* (? 1 => uint)}
        OptOptUnion = [? (? uint / bool)]
        OptOptUnion2 = [? (? (uint / bool))]
        PlusOpt = [+ (? uint)]
        OptPlus = [? (+ uint)]
        RangeOpt = [2*3 (? uint)]
        RangeRange = [2*3 (1*2 uint)]
        ExactExact = [2*2 (3*3 uint)]
        Gaps = [1*2 (2*2 uint)]
        OptGaps = [? (2*2 uint)]
        Named = [* NamedOpt]
        NamedOpt = (? uint)
        Default = [? (? uint .default 3)]
    """

    # (type name, (min_qty, max_qty) of the list's content, valid data, invalid data)
    cases = (
        ("AnyOpt", (0, None), ([], [1], [1, 2, 3]), (["a"], [1, "a"])),
        ("AnyOptMap", (0, None), ({}, {1: 2}), ({2: 2}, {1: "a"})),
        ("OptOptUnion", (0, 1), ([], [1], [True]), ([1, 2], ["a"])),
        ("OptOptUnion2", (0, 1), ([], [1], [True]), ([1, True], ["a"])),
        ("PlusOpt", (0, None), ([], [1, 2]), (["a"],)),
        ("OptPlus", (0, None), ([], [1, 2]), (["a"],)),
        ("RangeOpt", (0, 3), ([], [1, 2, 3]), ([1, 2, 3, 4],)),
        ("RangeRange", (2, 6), ([1, 2], [1] * 6), ([1], [1] * 7)),
        ("ExactExact", (6, 6), ([1] * 6,), ([1] * 5, [1] * 7)),
        ("Gaps", (1, 2), ([1, 2], [1, 2, 3, 4]), ([], [1], [1, 2, 3])),
        ("OptGaps", (0, 1), ([], [1, 2]), ([1], [1, 2, 3])),
        ("Named", (0, None), ([], [1, 2]), (["a"],)),
        ("Default", (0, 1), ([], [1]), ([1, 2],)),
    )

    def test_nested_quantifiers(self):
        my_types = zcbor.DataTranslator.from_cddl(cddl_string=self.cddl, default_max_qty=10).my_types
        for type_name, qty, valid, invalid in self.cases:
            with self.subTest(type_name=type_name):
                self.assertEqual(1, len(my_types[type_name].value))
                child = my_types[type_name].value[0]
                self.assertEqual(qty, (child.min_qty, child.max_qty))
                for data in valid:
                    my_types[type_name].validate_obj(data)
                for data in invalid:
                    with self.assertRaises(zcbor.CddlValidationError, msg=str(data)):
                        my_types[type_name].validate_obj(data)
        self.assertEqual(3, my_types["Default"].value[0].default.value)
        # Groups whose quantifiers can't be combined into one are kept.
        self.assertEqual("GROUP", my_types["Gaps"].value[0].type)
        gaps_child = my_types["Gaps"].value[0].value[0]
        self.assertEqual((2, 2), (gaps_child.min_qty, gaps_child.max_qty))

    def test_nested_quantifiers_default(self):
        for quantifier in ("*", "+"):
            with self.subTest(quantifier=quantifier):
                with self.assertRaisesRegex(
                    zcbor.CddlParsingError, "optional element inside a repetition"
                ):
                    zcbor.DataTranslator.from_cddl(cddl_string=f"T = [{quantifier} (? uint .default 3)]")

    def test_nested_quantifiers_corner_cases(self):
        cddl_res = zcbor.DataTranslator.from_cddl(
            cddl_string=p_corner_cases.read_text(encoding="utf-8"),
            default_max_qty=16,
        )
        nested = cddl_res.my_types["NestedQuantifiers"]
        decoded = nested.decode_obj([1, 2, True, "a", "b", b"", b"c", {1: None}], True)
        self.assertEqual([1, 2], decoded.anyopt)
        self.assertEqual([True], decoded.optopt)
        self.assertEqual([["a", "b"]], [p.tstr for p in decoded.pairs])
        self.assertEqual([b"", b"c"], decoded.optpair[0].bstr)
        self.assertEqual([1], [e.uintnil_key for e in decoded.optmap.uintnil])
        nested.validate_obj(["a", "b", "c", "d", {}])
        for data in (["a", "b", "c", {}], ["a", "b", b"", {}], [1, True, {}]):
            with self.assertRaises(zcbor.CddlValidationError, msg=str(data)):
                nested.validate_obj(data)


class CornerCaseTest(TestCase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        try:
            self.cddl_res = zcbor.DataTranslator.from_cddl(
                cddl_string=p_corner_cases.read_text(encoding="utf-8"),
                default_max_qty=16,
            )
        except zcbor.CddlParsingError as e:
            print(zcbor.format_parsing_error(e))
            raise


class TestUndefined(CornerCaseTest):
    def test_undefined_0(self):
        cddl = self.cddl_res.my_types["Simples"]
        test_yaml = "[true, false, true, null, [zcbor_undefined]]"

        decoded = cddl.decode_str_yaml(test_yaml, yaml_compat=True)
        self.assertEqual(True, decoded.boolval)

        encoded = cddl.str_to_yaml(cddl.from_yaml(test_yaml, yaml_compat=True), yaml_compat=True)
        self.assertEqual(safe_load(encoded), safe_load(test_yaml))


class TestFloat(CornerCaseTest):
    def test_float_0(self):
        cddl = self.cddl_res.my_types["Floats"]
        test_yaml = f"[3.1415, 1234567.89, 0.000123, 3.1415, 2.71828, 5.0, {1 / 3}]"

        decoded = cddl.decode_str_yaml(test_yaml)
        self.assertEqual(3.1415, decoded.float_16)
        self.assertEqual(1234567.89, decoded.float_32)
        self.assertEqual(0.000123, decoded.float_64)
        self.assertEqual(2, len(decoded.floats))
        self.assertEqual(5, decoded.floats[0])
        self.assertEqual(1 / 3, decoded.floats[1])

        encoded = cddl.str_to_yaml(cddl.from_yaml(test_yaml))
        self.assertEqual(safe_load(encoded), safe_load(test_yaml))


class TestYamlCompatibility(PopenTest):
    def test_yaml_compatibility(self):
        self.popen_test(
            [
                "zcbor",
                "validate",
                "-c",
                p_yaml_compat_cddl,
                "-i",
                p_yaml_compat_yaml,
                "-t",
                "Yaml_compatibility_example",
            ],
            exp_retcode=1,
        )
        self.popen_test(
            [
                "zcbor",
                "validate",
                "-c",
                p_yaml_compat_cddl,
                "-i",
                p_yaml_compat_yaml,
                "-t",
                "Yaml_compatibility_example",
                "--yaml-compatibility",
            ]
        )
        stdout1, _ = self.popen_test(
            [
                "zcbor",
                "convert",
                "-c",
                p_yaml_compat_cddl,
                "-i",
                p_yaml_compat_yaml,
                "-o",
                "-",
                "-t",
                "Yaml_compatibility_example",
                "--yaml-compatibility",
            ]
        )
        stdout2, _ = self.popen_test(
            [
                "zcbor",
                "convert",
                "-c",
                p_yaml_compat_cddl,
                "-i",
                "-",
                "-o",
                "-",
                "--output-as",
                "yaml",
                "-t",
                "Yaml_compatibility_example",
                "--yaml-compatibility",
            ],
            stdout1,
        )
        self.assertEqual(safe_load(stdout2), safe_load(p_yaml_compat_yaml.read_text(encoding="utf-8")))


class TestYamlFloatCompatibility(PopenTest):
    def test_yaml_float_compatibility(self):
        # Validate without --yaml-compatibility must fail.
        self.popen_test(
            [
                "zcbor",
                "validate",
                "-c",
                p_yaml_float_compat_cddl,
                "-i",
                p_yaml_float_compat_yaml,
                "-t",
                "float_types_t",
            ],
            exp_retcode=1,
        )
        # Validate with --yaml-compatibility must succeed.
        self.popen_test(
            [
                "zcbor",
                "validate",
                "-c",
                p_yaml_float_compat_cddl,
                "-i",
                p_yaml_float_compat_yaml,
                "-t",
                "float_types_t",
                "--yaml-compatibility",
            ]
        )
        # Convert YAML->CBOR->YAML roundtrip.
        stdout1, _ = self.popen_test(
            [
                "zcbor",
                "convert",
                "-c",
                p_yaml_float_compat_cddl,
                "-i",
                p_yaml_float_compat_yaml,
                "-o",
                "-",
                "-t",
                "float_types_t",
                "--yaml-compatibility",
            ]
        )
        stdout2, _ = self.popen_test(
            [
                "zcbor",
                "convert",
                "-c",
                p_yaml_float_compat_cddl,
                "-i",
                "-",
                "-o",
                "-",
                "--output-as",
                "yaml",
                "-t",
                "float_types_t",
                "--yaml-compatibility",
            ],
            stdout1,
        )
        # cbor2.loads() converts each float value in CBOR to a Python float value, which is a double-precision float.
        # The precision specified in the CDDL and contained in the CBOR hex string
        # as float16 (0xf9), float32 (0xfa), or float64 (0xfb) is not preserved during conversion.
        result = safe_load(stdout2)
        original = safe_load(p_yaml_float_compat_yaml.read_text(encoding="utf-8"))
        # Extract the float values from the original YAML for comparison.
        expected_values = []
        for d in original:
            if isinstance(d, dict):
                value = next(iter(d.values()))  # {zcbor_float16: 1.0} -> 1.0
            else:
                value = d  # plain floats
            expected_values.append(value)
        # check if the number of floats is the same
        self.assertEqual(len(expected_values), len(result))
        # check if the float values are approximately equal (considering precision loss)
        for expected_val, result_val in zip(expected_values, result):
            self.assertAlmostEqual(expected_val, result_val, places=2)


class TestFloatYamlCompat(TestCase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        try:
            self.cddl_res = zcbor.DataTranslator.from_cddl(
                cddl_string=p_yaml_float_compat_cddl.read_text(encoding="utf-8"),
                default_max_qty=16,
            )
        except zcbor.CddlParsingError as e:
            print(zcbor.format_parsing_error(e))
            raise

    # CBOR bytes must contain correct precision markers (0xf9, 0xfa, 0xfb).
    def test_float_conversion(self):
        cddl = self.cddl_res.my_types["float_types_t"]
        test_yaml = (
            "[{zcbor_float16: 1.0}, {zcbor_float32: 1.0}, {zcbor_float64: 1.0}, {zcbor_float32: 1.0}]"
        )

        cbor_bytes = cddl.from_yaml(test_yaml, yaml_compat=True)
        # float16 marker
        self.assertIn(b"\xf9", cbor_bytes)
        # float32 marker
        self.assertIn(b"\xfa", cbor_bytes)
        # float64 marker
        self.assertIn(b"\xfb", cbor_bytes)
        # undefined float in cddl, should be encoded as float32 ad defined in YAML
        self.assertIn(b"\xfa", cbor_bytes)


class TestFloatValues(TestCase):
    """Test that zcbor_float* values in YAML/JSON are checked by value, like CBOR floats."""

    def setUp(self):
        self.types = zcbor.DataTranslator.from_cddl(
            cddl_string="""
            L = [1.5]
            M = {1.5 => uint}
            R = [1.0..2.0]
            E = [1.1]
            D = {* float => uint}
            A = [* float]
            Gt = [float .gt 1.0]
            Ge = [float .ge 1.0]
            Lt = [float .lt 1.0]
            Le = [float .le 1.0]
            """,
            default_max_qty=16,
        ).my_types

    def check(self, typ, json_str, cbor_hex, valid=True):
        """Check that json_str converts to cbor_hex, or that both are rejected if not valid."""
        cddl = self.types[typ]
        with self.subTest(typ=typ, json_str=json_str):
            if valid:
                self.assertEqual(cbor_hex, cddl.from_json(json_str, yaml_compat=True).hex())
                self.assertEqual(cbor_hex, cddl.from_yaml(json_str, yaml_compat=True).hex())
                cddl.validate_str(bytes.fromhex(cbor_hex))
            else:
                for convert in (cddl.from_json, cddl.from_yaml):
                    with self.assertRaises(zcbor.CddlValidationError):
                        convert(json_str, yaml_compat=True)
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl.validate_str(bytes.fromhex(cbor_hex))

    def test_values(self):
        for prec, enc15, enc25 in (
            (16, "f93e00", "f94100"),
            (32, "fa3fc00000", "fa40200000"),
            (64, "fb3ff8000000000000", "fb4004000000000000"),
        ):
            for val, enc, valid in ((1.5, enc15, True), (2.5, enc25, False)):
                f = f'{{"zcbor_float{prec}": {val}}}'
                self.check("L", f"[{f}]", "81" + enc, valid)
                self.check("M", f'{{"zcbor_keyval0": {{"key": {f}, "val": 1}}}}', f"a1{enc}01", valid)
                self.check("R", f"[{f}]", "81" + enc, valid)
        # The value is rounded to the precision, as in the CBOR.
        self.check("E", '[{"zcbor_float16": 1.1}]', "81f93c66", valid=False)
        self.check("E", '[{"zcbor_float64": 1.1}]', "81fb3ff199999999999a")
        # Each value keeps its own encoding, also when equal to another.
        self.check(
            "A",
            '[{"zcbor_float16": 1.5}, 1.5, {"zcbor_float32": 1.5}, {"zcbor_float64": 1.5}]',
            "84f93e00fb3ff8000000000000fa3fc00000fb3ff8000000000000",
        )

    def test_nan(self):
        """Test that a NaN wrapper is outside every range, and unequal to another NaN."""
        for prec, enc in ((16, "f97e00"), (32, "fa7fc00000"), (64, "fb7ff8000000000000")):
            f = f'{{"zcbor_float{prec}": NaN}}'
            for typ in ("Gt", "Ge", "Lt", "Le"):
                self.check(typ, f"[{f}]", "81" + enc, valid=False)
            keyvals = (f'"zcbor_keyval{i}": {{"key": {f}, "val": {i}}}' for i in range(2))
            self.check("D", "{" + ", ".join(keyvals) + "}", f"a2{enc}00{enc}01")

    def test_duplicate_keys(self):
        """Test that zcbor_keyval keys with the same value give a single map entry, like plain
        float keys and CBOR keys, with the first key and the last value. NaN keys are all
        different, like in CBOR."""
        cddl = self.types["D"]
        f16 = '{"zcbor_float16": %s}'
        for keys, exp in (
            (("1.5", "1.5"), "a1fb3ff800000000000001"),
            ((f16 % 1.5, f16 % 1.5), "a1f93e0001"),
            ((f16 % 1.5, "1.5"), "a1f93e0001"),
            (("1.5", f16 % 1.5), "a1fb3ff800000000000001"),
            ((f16 % 1.5, '{"zcbor_float32": 1.5}'), "a1f93e0001"),
            ((f16 % 1.5, f16 % 2.5), "a2f93e0000f9410001"),
            ((f16 % "NaN", f16 % "NaN"), "a2f97e0000f97e0001"),
        ):
            keyvals = (f'"zcbor_keyval{i}": {{"key": {key}, "val": {i}}}' for i, key in enumerate(keys))
            self.check("D", "{" + ", ".join(keyvals) + "}", exp)
        for cbor_hex, num_entries in (
            ("a2f93e0000f93e0001", 1),
            ("a2f93e0000fb3ff800000000000001", 1),
            ("a2f97e0000f97e0001", 2),
        ):
            with self.subTest(cbor_hex=cbor_hex):
                out = cddl.str_to_json(bytes.fromhex(cbor_hex), yaml_compat=True)
                self.assertEqual(num_entries, len(safe_load(out)))


class TestFloatInBstr(PopenTest, TempdTest):
    """Test that zcbor_float* values inside zcbor_bstr are encoded with their precision."""

    cddl = "F16 = [bstr .cbor float16]\nB = [bstr]\n"
    cases = (
        ("F16", '[{"zcbor_bstr": {"zcbor_float16": 1.5}}]', "8143f93e00"),
        ("B", '[{"zcbor_bstr": {"zcbor_float16": 1.5}}]', "8143f93e00"),
        ("B", '[{"zcbor_bstr": {"zcbor_float32": 1.5}}]', "8145fa3fc00000"),
        ("B", '[{"zcbor_bstr": [{"zcbor_bstr": {"zcbor_float16": 1.5}}]}]', "81458143f93e00"),
    )

    def test_api(self):
        types = zcbor.DataTranslator.from_cddl(cddl_string=self.cddl, default_max_qty=16).my_types
        for typ, data, exp in self.cases:
            for canonical in (False, True):
                with self.subTest(typ=typ, data=data, canonical=canonical):
                    cddl = types[typ]
                    for convert in (cddl.from_json, cddl.from_yaml):
                        self.assertEqual(exp, convert(data, yaml_compat=True, canonical=canonical).hex())
                    cddl.decode_str_yaml(data, yaml_compat=True, canonical=canonical)

    def test_cli(self):
        cddl_path = Path(self.tempd, "float_bstr.cddl")
        cddl_path.write_text(self.cddl, encoding="utf-8")
        for typ, data, exp in self.cases:
            for input_as in ("json", "yaml"):
                args = ["zcbor", "validate", "-c", str(cddl_path), "-t", typ, "-i", "-"]
                args += ["--input-as", input_as, "--yaml-compatibility"]
                with self.subTest(typ=typ, data=data, input_as=input_as):
                    self.popen_test(args, data.encode())
                args[1] = "convert"
                args += ["-o", "-", "--output-as", "cborhex"]
                for canonical in ([], ["--output-canonical"]):
                    with self.subTest(typ=typ, data=data, input_as=input_as, canonical=canonical):
                        out, _ = self.popen_test(args + canonical, data.encode())
                        self.assertEqual(exp, out.decode().replace("\r\n", "\n").strip())


class TestFloatInAny(TestFloatInBstr):
    """Test that any accepts zcbor_float* values, and encodes them with their precision."""

    cddl = "L = [any]\nM = {* any => any}\n"
    f16, f32 = '{"zcbor_float16": 1.5}', '{"zcbor_float32": 2.5}'
    cases = (
        ("L", f"[{f16}]", "81f93e00"),
        ("L", f"[{f32}]", "81fa40200000"),
        ("L", '[{"zcbor_float64": 1.5}]', "81fb3ff8000000000000"),
        ("L", f'[{{"zcbor_tag": 1234, "zcbor_tag_val": {f16}}}]', "81d904d2f93e00"),
        ("M", f'{{"zcbor_keyval0": {{"key": {f16}, "val": 1}}}}', "a1f93e0001"),
        ("M", f'{{"a": {f32}}}', "a16161fa40200000"),
        ("M", f'{{"zcbor_keyval0": {{"key": {f16}, "val": {f32}}}}}', "a1f93e00fa40200000"),
    )


class TestIntmax(CornerCaseTest):
    def test_intmax1(self):
        cddl = self.cddl_res.my_types["Intmax1"]
        test_yaml = f"[-128, 127, 255, -32768, 32767, 65535, -2147483648, 2147483647, 4294967295, -9223372036854775808, 9223372036854775807, 18446744073709551615]"
        decoded = cddl.decode_str_yaml(test_yaml)

    def test_intmax2(self):
        cddl = self.cddl_res.my_types["Intmax2"]
        test_yaml1 = f"[-128, 0, -32768, 0, -2147483648, 0, -9223372036854775808, 0]"
        decoded = cddl.decode_str_yaml(test_yaml1)
        self.assertEqual(decoded.INT_8, -128)
        self.assertEqual(decoded.UINT_8, 0)
        self.assertEqual(decoded.INT_16, -32768)
        self.assertEqual(decoded.UINT_16, 0)
        self.assertEqual(decoded.INT_32, -2147483648)
        self.assertEqual(decoded.UINT_32, 0)
        self.assertEqual(decoded.INT_64, -9223372036854775808)
        self.assertEqual(decoded.UINT_64, 0)

        test_yaml2 = f"[127, 255, 32767, 65535, 2147483647, 4294967295, 9223372036854775807, 18446744073709551615]"
        decoded = cddl.decode_str_yaml(test_yaml2)
        self.assertEqual(decoded.INT_8, 127)
        self.assertEqual(decoded.UINT_8, 255)
        self.assertEqual(decoded.INT_16, 32767)
        self.assertEqual(decoded.UINT_16, 65535)
        self.assertEqual(decoded.INT_32, 2147483647)
        self.assertEqual(decoded.UINT_32, 4294967295)
        self.assertEqual(decoded.INT_64, 9223372036854775807)
        self.assertEqual(decoded.UINT_64, 18446744073709551615)


class TestInvalidIdentifiers(CornerCaseTest):
    def test_invalid_identifiers0(self):
        cddl = self.cddl_res.my_types["InvalidIdentifiers"]
        test_yaml = "['1one', 2, '{[a-z]}']"
        decoded = cddl.decode_str_yaml(test_yaml)
        self.assertTrue(decoded.f_1one_tstr)
        self.assertTrue(decoded.f_)
        self.assertTrue(decoded.a_z_tstr)


class TestUnionIntQuantified(CornerCaseTest):
    def test_union_int_opt2(self):
        cddl = self.cddl_res.my_types["UnionIntOpt2"]
        self.assertEqual([], cddl.decode_str(cbor2.dumps({})).union.uint3uint)
        self.assertEqual([5], cddl.decode_str(cbor2.dumps({3: 5})).union.uint3uint)

        # CDDL choices are tried in order (RFC 8610 Appendix A), so the first member matches
        # nothing and wins, and 4: true is left over. The C decoder fails in the same way.
        with self.assertRaises(zcbor.CddlValidationError):
            cddl.decode_str(cbor2.dumps({4: True}))


class TestExactCount(CornerCaseTest):
    """Exact counts are enforced, with one repetition too few or too many of each element."""

    def check(self, type_name, valid, invalid):
        cddl = self.cddl_res.my_types[type_name]
        for obj in valid:
            with self.subTest(type=type_name, obj=obj):
                self.assertTrue(cddl.validate_str(cbor2.dumps(obj)))
        for obj in invalid:
            with self.subTest(type=type_name, obj=obj):
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl.validate_str(cbor2.dumps(obj))

    def test_exact_count(self):
        self.check(
            "ExactCount",
            [[5, 5, None, None, 1, "x", ["ab", "ab"], 7], [5, 5, None, None, 1, 2, 7]],
            [
                [5, None, None, 1, 2, 7],
                [5, 5, 5, None, None, 1, 2, 7],
                [5, 5, None, 1, 2, 7],
                [5, 5, None, None, None, 1, 2, 7],
                [5, 5, None, None, 1, 2, 3, 7],
                [5, 5, None, None, 1, 2, ["ab"], 7],
                [5, 5, None, None, 1, 2, ["ab", "ab", "ab"], 7],
            ],
        )

    def test_exact_count_simples(self):
        u = cbor2.undefined
        elems = [[u, u], [True, True], [False, False], [1.5, 1.5]]
        invalid = []
        for i in range(len(elems)):
            for n in (1, 3):
                obj = elems[:i] + [[elems[i][0]] * n] + elems[i + 1 :]
                invalid.append([e for elem in obj for e in elem])
        self.check("ExactCountSimples", [[e for elem in elems for e in elem]], invalid)

    def test_exact_count_any(self):
        self.check("ExactCountAny", [[1, None]], [[1], [1, None, 2]])

    def test_exact_count_one(self):
        self.check(
            "ExactCountOne",
            [[5, None, 6, 7, 1]],
            [
                [None, 6, 7, 1],
                [5, 5, None, 6, 7, 1],
                [5, 6, 7, 1],
                [5, None, None, 6, 7, 1],
                [5, None, 1],
                [5, None, 6, 7, 6, 7, 1],
            ],
        )

    def test_opt_exact_count(self):
        self.check("OptExactCount", [[5], [5, 5], [5, 5, 6]], [[5, 5, 5, 5]])

    def test_exact_count_ref(self):
        self.check(
            "ExactCountRef",
            [[5, 5, 6, 6, 6, 7, 7, 7, 7, 1]],
            [
                [5, 6, 6, 6, 7, 7, 7, 7, 1],
                [5, 5, 5, 6, 6, 6, 7, 7, 7, 7, 1],
                [5, 5, 6, 6, 7, 7, 7, 7, 1],
                [5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 1],
                [5, 5, 6, 6, 6, 7, 7, 7, 1],
                [5, 5, 6, 6, 6, 7, 7, 7, 7, 7, 1],
            ],
        )

    def test_exact_count_opt_ref(self):
        self.check(
            "ExactCountOptRef",
            [["x"], [7, 7, 8, 8, 8, 8, "x"]],
            [[7, "x"], [7, 7, 7, "x"], [8, "x"], [7, 7, 8, 8, 8, "x"]],
        )

    def test_exact_count_nested(self):
        self.check(
            "ExactCountNested",
            [[[5, 5], [5, 5], 6, 7, 6, 7, [8, 8]]],
            [
                [[5, 5], 6, 7, 6, 7, [8, 8]],
                [[5, 5], [5, 5], [5, 5], 6, 7, 6, 7, [8, 8]],
                [[5, 5], [5], 6, 7, 6, 7, [8, 8]],
                [[5, 5, 5], [5, 5], 6, 7, 6, 7, [8, 8]],
                [[5, 5], [5, 5], 6, 7, [8, 8]],
                [[5, 5], [5, 5], 6, 7, 6, 7, 6, 7, [8, 8]],
                [[5, 5], [5, 5], 6, 7, 6, 7, [8]],
                [[5, 5], [5, 5], 6, 7, 6, 7, [8, 8, 8]],
            ],
        )

    def test_exact_count_union(self):
        self.check("ExactCountUnion", [[5, 5], [6, 6], ["x"]], [[5], [5, 5, 5], [6], [6, 6, 6]])

    def test_exact_count_rep_union(self):
        self.check("ExactCountRepUnion", [[5, 5, "x", 5, 5]], [[5, "x"], [5, 5, 5, "x"]])

    def test_exact_count_var(self):
        self.check("ExactCountVar", [["x", 5, 5, True], [5, 5]], [["x", 5, True], ["x", 5, 5, 5, True]])


class TestIntSize(PopenTest, TempdTest):
    def do_test_int_size(self, mode, defines_arg, bit_size):
        self.popen_test(
            [
                "zcbor",
                "code",
                "--cddl",
                p_corner_cases,
                "-t",
                "Intmax1",
                "Intmax2",
                "Intmax4",
                "Intmax5",
                "Intmax6",
                "DefaultInt",
                f"--{mode}",
                "--default-bit-size",
                str(bit_size),
                "--output-cmake",
                self.tempd / "intmax.cmake",
            ]
            + defines_arg
        )

        expected_output_types = [
            "int8_t Intmax2_INT_8",
            "uint8_t Intmax2_UINT_8",
            "int16_t Intmax2_INT_16",
            "uint16_t Intmax2_UINT_16",
            "int32_t Intmax2_INT_32",
            "uint32_t Intmax2_UINT_32",
            "int64_t Intmax2_INT_64",
            "uint64_t Intmax2_UINT_64",
            "int16_t Intmax6_INT_8_PLUS1",
            "int16_t Intmax6_UINT_8_PLUS1",
            "int32_t Intmax6_INT_16_PLUS1",
            "uint32_t Intmax6_UINT_16_PLUS1",
            "int64_t Intmax6_INT_32_PLUS1",
            "uint64_t Intmax6_UINT_32_PLUS1",
            f"int{bit_size}_t DefaultInt_int",
            f"uint{bit_size}_t DefaultInt_uint",
        ]

        expected_defines = {
            "INTMAX1_INT_8_MIN_VAL": "INT8_MIN",
            "INTMAX1_INT_8_MAX_VAL": "INT8_MAX",
            "INTMAX1_UINT_8_MAX_VAL": "UINT8_MAX",
            "INTMAX1_INT_16_MIN_VAL": "INT16_MIN",
            "INTMAX1_INT_16_MAX_VAL": "INT16_MAX",
            "INTMAX1_UINT_16_MAX_VAL": "UINT16_MAX",
            "INTMAX1_INT_32_MIN_VAL": "INT32_MIN",
            "INTMAX1_INT_32_MAX_VAL": "INT32_MAX",
            "INTMAX1_UINT_32_MAX_VAL": "UINT32_MAX",
            "INTMAX1_INT_64_MIN_VAL": "INT64_MIN",
            "INTMAX1_INT_64_MAX_VAL": "INT64_MAX",
            "INTMAX1_UINT_64_MAX_VAL": "UINT64_MAX",
            "INTMAX4_INT_8_MIN_VAL": "INT8_MIN",
            "INTMAX4_INT_8_MAX_VAL": "INT8_MAX",
            "INTMAX4_UINT_8_MAX_VAL": "UINT8_MAX",
            "INTMAX4_INT_16_MIN_VAL": "INT16_MIN",
            "INTMAX4_INT_16_MAX_VAL": "INT16_MAX",
            "INTMAX4_UINT_16_MAX_VAL": "UINT16_MAX",
            "INTMAX4_INT_32_MIN_VAL": "INT32_MIN",
            "INTMAX4_INT_32_MAX_VAL": "INT32_MAX",
            "INTMAX4_UINT_32_MAX_VAL": "UINT32_MAX",
            "INTMAX4_INT_64_MIN_VAL": "INT64_MIN",
            "INTMAX4_INT_64_MAX_VAL": "INT64_MAX",
            "INTMAX4_UINT_64_MAX_VAL": "UINT64_MAX",
            "INTMAX5_INT_8_MIN_PLUS1_VAL": "-129",
            "INTMAX5_INT_8_MAX_PLUS1_VAL": "128",
            "INTMAX5_UINT_8_MAX_PLUS1_VAL": "256",
            "INTMAX5_INT_16_MIN_PLUS1_VAL": "-32769",
            "INTMAX5_INT_16_MAX_PLUS1_VAL": "32768",
            "INTMAX5_UINT_16_MAX_PLUS1_VAL": "65536",
            "INTMAX5_INT_32_MIN_PLUS1_VAL": "-2147483649LL",
            "INTMAX5_INT_32_MAX_PLUS1_VAL": "2147483648",
            "INTMAX5_UINT_32_MAX_PLUS1_VAL": "4294967296ULL",
        }

        lit_func = "put" if mode == "encode" else "expect"
        lit_p_func = "encode" if mode == "encode" else "pexpect"
        result_var = "input" if mode == "encode" else "result"
        expected_output_code = [
            f"zcbor_int32_{lit_func}(state, (INTMAX1_INT_8_MIN_VAL)",
            f"zcbor_uint32_{lit_func}(state, (INTMAX1_INT_8_MAX_VAL)",
            f"zcbor_uint32_{lit_func}(state, (INTMAX1_UINT_8_MAX_VAL)",
            f"zcbor_int32_{lit_func}(state, (INTMAX1_INT_16_MIN_VAL)",
            f"zcbor_uint32_{lit_func}(state, (INTMAX1_INT_16_MAX_VAL)",
            f"zcbor_uint32_{lit_func}(state, (INTMAX1_UINT_16_MAX_VAL)",
            f"zcbor_int32_{lit_func}(state, (INTMAX1_INT_32_MIN_VAL)",
            f"zcbor_uint32_{lit_func}(state, (INTMAX1_INT_32_MAX_VAL)",
            f"zcbor_uint32_{lit_func}(state, (INTMAX1_UINT_32_MAX_VAL)",
            f"zcbor_int64_{lit_func}(state, (INTMAX1_INT_64_MIN_VAL)",
            f"zcbor_uint64_{lit_func}(state, (INTMAX1_INT_64_MAX_VAL)",
            f"zcbor_uint64_{lit_func}(state, (INTMAX1_UINT_64_MAX_VAL)",
            f"zcbor_int8_{mode}(state, (&(*{result_var}).Intmax2_INT_8)",
            f"zcbor_uint8_{mode}(state, (&(*{result_var}).Intmax2_UINT_8)",
            f"zcbor_int16_{mode}(state, (&(*{result_var}).Intmax2_INT_16)",
            f"zcbor_uint16_{mode}(state, (&(*{result_var}).Intmax2_UINT_16)",
            f"zcbor_int32_{mode}(state, (&(*{result_var}).Intmax2_INT_32)",
            f"zcbor_uint32_{mode}(state, (&(*{result_var}).Intmax2_UINT_32)",
            f"zcbor_int64_{mode}(state, (&(*{result_var}).Intmax2_INT_64)",
            f"zcbor_uint64_{mode}(state, (&(*{result_var}).Intmax2_UINT_64)",
            f"&(*{result_var}).Intmax4_INT_8_MIN_count, ZCBOR_CUSTOM_CAST_FP(zcbor_int32_{lit_p_func}), state, (&(int32_t){{INTMAX4_INT_8_MIN_VAL}})",
            f"&(*{result_var}).Intmax4_INT_8_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint32_{lit_p_func}), state, (&(uint32_t){{INTMAX4_INT_8_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_UINT_8_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint32_{lit_p_func}), state, (&(uint32_t){{INTMAX4_UINT_8_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_INT_16_MIN_count, ZCBOR_CUSTOM_CAST_FP(zcbor_int32_{lit_p_func}), state, (&(int32_t){{INTMAX4_INT_16_MIN_VAL}})",
            f"&(*{result_var}).Intmax4_INT_16_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint32_{lit_p_func}), state, (&(uint32_t){{INTMAX4_INT_16_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_UINT_16_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint32_{lit_p_func}), state, (&(uint32_t){{INTMAX4_UINT_16_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_INT_32_MIN_count, ZCBOR_CUSTOM_CAST_FP(zcbor_int32_{lit_p_func}), state, (&(int32_t){{INTMAX4_INT_32_MIN_VAL}})",
            f"&(*{result_var}).Intmax4_INT_32_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint32_{lit_p_func}), state, (&(uint32_t){{INTMAX4_INT_32_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_UINT_32_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint32_{lit_p_func}), state, (&(uint32_t){{INTMAX4_UINT_32_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_INT_64_MIN_count, ZCBOR_CUSTOM_CAST_FP(zcbor_int64_{lit_p_func}), state, (&(int64_t){{INTMAX4_INT_64_MIN_VAL}})",
            f"&(*{result_var}).Intmax4_INT_64_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint64_{lit_p_func}), state, (&(uint64_t){{INTMAX4_INT_64_MAX_VAL}})",
            f"&(*{result_var}).Intmax4_UINT_64_MAX_count, ZCBOR_CUSTOM_CAST_FP(zcbor_uint64_{lit_p_func}), state, (&(uint64_t){{INTMAX4_UINT_64_MAX_VAL}}),",
            f"zcbor_int32_{lit_func}(state, (INTMAX5_INT_8_MIN_PLUS1_VAL))",
            f"zcbor_uint32_{lit_func}(state, (INTMAX5_INT_8_MAX_PLUS1_VAL))",
            f"zcbor_uint32_{lit_func}(state, (INTMAX5_UINT_8_MAX_PLUS1_VAL))",
            f"zcbor_int32_{lit_func}(state, (INTMAX5_INT_16_MIN_PLUS1_VAL))",
            f"zcbor_uint32_{lit_func}(state, (INTMAX5_INT_16_MAX_PLUS1_VAL))",
            f"zcbor_uint32_{lit_func}(state, (INTMAX5_UINT_16_MAX_PLUS1_VAL))",
            f"zcbor_int64_{lit_func}(state, (INTMAX5_INT_32_MIN_PLUS1_VAL))",
            f"zcbor_uint32_{lit_func}(state, (INTMAX5_INT_32_MAX_PLUS1_VAL))",
            f"zcbor_uint64_{lit_func}(state, (INTMAX5_UINT_32_MAX_PLUS1_VAL))",
            f"zcbor_int16_{mode}(state, (&(*{result_var}).Intmax6_INT_8_PLUS1)",
            f"zcbor_int16_{mode}(state, (&(*{result_var}).Intmax6_UINT_8_PLUS1)",
            f"zcbor_int32_{mode}(state, (&(*{result_var}).Intmax6_INT_16_PLUS1)",
            f"zcbor_uint32_{mode}(state, (&(*{result_var}).Intmax6_UINT_16_PLUS1)",
            f"zcbor_int64_{mode}(state, (&(*{result_var}).Intmax6_INT_32_PLUS1)",
            f"zcbor_uint64_{mode}(state, (&(*{result_var}).Intmax6_UINT_32_PLUS1)",
            f"zcbor_int{bit_size}_{mode}(state, (&(*{result_var}).DefaultInt_int)",
            f"zcbor_uint{bit_size}_{mode}(state, (&(*{result_var}).DefaultInt_uint)",
        ]

        if defines_arg == []:
            # Create expected_output_code_lit for use when not using --defines
            # Replace usage of defined constants with their literal values
            expected_output_code_lit = []
            for e in expected_output_code:
                e2 = e
                for n, v in expected_defines.items():
                    e2 = e2.replace(n, v)
                expected_output_code_lit.append(e2)

        output_c = (self.tempd / "src" / f"intmax_{mode}.c").read_text()
        output_h = (self.tempd / "include" / f"intmax_{mode}.h").read_text()
        output_h_types = (self.tempd / "include" / "intmax_types.h").read_text()

        for e in expected_output_types:
            self.assertIn(e, output_h_types, f"Expected '{e}' in output_h_types")

        for n in expected_defines:
            self.assertNotIn(f"#define {n}", output_h, f"Expected no '{n}' in output_h")

        if defines_arg == []:
            for n, v in expected_defines.items():
                self.assertNotIn(
                    f"#define {n} ({v})", output_h_types, f"Expected no '{n}' in output_h_types"
                )
            for e in expected_output_code_lit:
                self.assertIn(e, output_c, f"Expected '{e}' in output_c")
        else:
            for n, v in expected_defines.items():
                self.assertIn(f"#define {n} ({v})", output_h_types, f"Expected '{n}' in output_h_types")
            for e in expected_output_code:
                self.assertIn(e, output_c, f"Expected '{e}' in output_c")

    def test_int_size(self):
        """Test that the correct integer types are generated for different bit sizes."""

        for mode in ("decode", "encode"):
            for defines_arg in ([], ["--defines"]):
                for bit_size in (8, 16, 32, 64):
                    self.do_test_int_size(mode, defines_arg, bit_size)


class TestBoundsHashSeed(PopenTest):
    def test_bounds_hash_seed(self):
        """The value bounds don't depend on the order the control operators are applied in."""
        cddl = (
            "a = int .ge 5 .size 2\n"
            "b = uint .le 5 .size 1\n"
            "c = (0..10) .size 1\n"
            "d = int .size 1 .lt 127\n"
            "e = int .lt 100 .ge -100 .size 1\n"
            "f = uint .ge 5 .gt 5\n"
            "g = uint .size 1 .eq 5\n"
            "h = int .ge 10 .eq 5\n"
            "i = uint .size 1 .eq 1000\n"
            "j = uint .le 3 .eq 5\n"
            "k = int .size 1 .lt 0 .eq -5\n"
            "l = nint .size 1 .eq -129\n"
            'm = tstr .size 3 .eq "abc"\n'
            "n = 5 .le 7 .size 1 .gt 3\n"
            "o = 1000 .le 3 .size 1\n"
        )
        script = (
            "import sys, zcbor\n"
            "for line in sys.stdin.read().splitlines():\n"
            "    try:\n"
            "        t = zcbor.CddlParser.from_cddl(cddl_string=line).my_types[line[0]]\n"
            "        print(line[0], t.value, t.min_value, t.min_value_inclusive, t.max_value,"
            " t.max_value_inclusive)\n"
            "    except zcbor.CddlParsingError as e:\n"
            "        print(line[0], e)\n"
        )
        expected = [
            "a None 5 True 32767 True",
            "b None None True 5 True",
            "c None 0 True 10 True",
            "d None -128 True 127 False",
            "e None -100 True 100 False",
            "f None 5 False None True",
            "g 5 5 True 5 True",
            "h .eq value 5 doesn't satisfy .ge 10. Minimum value: 10.",
            "i .eq value 1000 doesn't satisfy .size 1. Maximum value: 255.",
            "j .eq value 5 doesn't satisfy .le 3. Maximum value: 3.",
            "k -5 None True None True",
            "l .eq value -129 doesn't satisfy .size 1. Minimum value: -128.",
            "m abc None True None True",
            "n 5 5 True 5 True",
            "o Value 1000 doesn't satisfy .size 1. Maximum value: 255.",
        ]
        # The control operators were once applied in set order, which depends on the hash seed.
        for seed in range(10):
            stdout, _ = self.popen_test(
                [executable, "-c", script],
                cddl.encode("utf-8"),
                env={**environ, "PYTHONHASHSEED": str(seed)},
            )
            self.assertEqual(expected, stdout.decode("utf-8").splitlines(), f"seed {seed}")


class TestCborIntRange(PopenTest, TempdTest):
    """Integer values and bounds must be within CBOR's range, -2^64 to 2^64-1."""

    # (CDDL, the integer outside the range)
    outside = (
        ("-18446744073709551617", -(2**64) - 1),
        ("int .ge -18446744073709551617", -(2**64) - 1),
        ("int .eq -18446744073709551617", -(2**64) - 1),
        ("-18446744073709551617..0", -(2**64) - 1),
        ("18446744073709551616", 2**64),
        ("uint .le 18446744073709551616", 2**64),
        ("0..18446744073709551616", 2**64),
        ("18446744073709551616 .size 8", 2**64),
        ("uint .size 8 .eq 18446744073709551616", 2**64),
        ("nint .size 8 .eq -18446744073709551617", -(2**64) - 1),
    )

    @staticmethod
    def error(val):
        return f"Integer {val} is outside the range of CBOR integers (-2^64 to 2^64-1)."

    def test_outside(self):
        for cddl, val in self.outside:
            with self.subTest(cddl=cddl):
                with self.assertRaisesRegex(zcbor.CddlParsingError, f"^{escape(self.error(val))}$"):
                    cp_from_cddl(f"foo = {cddl}")

    def test_upper_limit(self):
        for cddl, attr, val in (
            ("18446744073709551615", "value", 2**64 - 1),
            ("uint .le 18446744073709551615", "max_value", 2**64 - 1),
        ):
            parsed = cp_from_cddl(f"foo = {cddl}").my_types["foo"]
            self.assertEqual(val, getattr(parsed, attr), cddl)

    def test_lower_limit(self):
        for cddl, attr in (
            ("-18446744073709551616", "value"),
            ("int .ge -18446744073709551616", "min_value"),
            ("-18446744073709551616..-1", "min_value"),
        ):
            parsed = cp_from_cddl(f"foo = {cddl}").my_types["foo"]
            self.assertEqual(-(2**64), getattr(parsed, attr), cddl)

    def code_args(self, cddl):
        cddl_path = self.tempd / "test.cddl"
        cddl_path.write_text(f"foo = {cddl}\n", encoding="utf-8")
        return ["zcbor", "code", "-c", cddl_path, "-d", "-e", "-t", "foo"] + [
            "--output-cmake",
            self.tempd / "x.cmake",
        ]

    def test_outside_cli(self):
        for cddl, val in self.outside:
            with self.subTest(cddl=cddl):
                stdout, stderr = self.popen_test(self.code_args(cddl), exp_retcode=1)
                self.assertIn(
                    f"CDDL parsing error:\n{self.error(val)}\n",
                    stdout.decode("utf-8").replace("\r\n", "\n"),
                )
                self.assertNotIn("Traceback", stderr.decode("utf-8"))

    def test_upper_limit_cli(self):
        self.popen_test(self.code_args("uint .le 18446744073709551615"))


class TestUintRangeMin(TestCase):
    def test_uint_range_min(self):
        """A uint range's minimum isn't raised to the smallest value of its encoded size."""
        for min_value, max_value in ((70000, 80000), (5000000000, 6000000000), (300, 70000)):
            cddl = f"foo = {min_value}..{max_value}"
            parsed = cp_from_cddl(cddl).my_types["foo"]
            self.assertEqual((min_value, max_value), (parsed.min_value, parsed.max_value), cddl)
            test = zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=16).my_types["foo"]
            self.assertTrue(test.validate_obj(min_value), cddl)
            with self.assertRaises(zcbor.CddlValidationError):
                test.validate_obj(min_value - 1)


class TestIntRangeNames(TestCase):
    def test_int_range_names(self):
        """Unlabeled integer ranges are named after their type, without byte sizes."""
        for cddl, name in (
            ("0..300", "uint"),
            ("1..5", "uint"),
            ("300..70000", "uint"),
            ("-10..-5", "nint"),
            ("-70000..-300", "nint"),
            ("-5..300", "int"),
            ("x: 0..300", "x"),
            ("float16-32", "float16_32"),
            ("bstr .size (1..3)", "bstr1_3"),
            ("tstr .size 3", "tstr3"),
        ):
            parsed = cp_from_cddl(f"foo = [{cddl}]").my_types["foo"]
            self.assertEqual(name, parsed.value[0].generate_base_name(), cddl)


class TestIntSizeRange(PopenTest, TempdTest):
    """.size with a range is rejected for integers, which RFC 8610 doesn't define."""

    rejected = (
        ("uint .size (1..2)", "uint"),
        ("int .size (1..2)", "int"),
        ("nint .size (2..3)", "nint"),
    )
    # (CDDL, min_value, max_value)
    accepted = (("int .size 1", -128, 127), ("nint .size 1", -128, -1), ("0..65535", 0, 65535))

    @staticmethod
    def error(type_name):
        return (
            f".size with a range is not supported for {type_name} (RFC 8610 defines .size on "
            "integers only as uint .size N). Use a range of values instead."
        )

    def test_rejected(self):
        for cddl, type_name in self.rejected:
            with self.subTest(cddl=cddl):
                with self.assertRaisesRegex(
                    zcbor.CddlParsingError, f"^{escape(self.error(type_name))}$"
                ):
                    cp_from_cddl(f"foo = {cddl}")

    def test_accepted(self):
        for cddl, min_value, max_value in self.accepted:
            parsed = cp_from_cddl(f"foo = {cddl}").my_types["foo"]
            self.assertEqual((min_value, max_value), (parsed.min_value, parsed.max_value), cddl)

    def code_args(self, cddl):
        cddl_path = self.tempd / "test.cddl"
        cddl_path.write_text(f"foo = {cddl}\n", encoding="utf-8")
        return ["zcbor", "code", "-c", cddl_path, "-d", "-e", "-t", "foo"] + [
            "--output-cmake",
            self.tempd / "x.cmake",
        ]

    def test_cli(self):
        for cddl, type_name in self.rejected:
            with self.subTest(cddl=cddl):
                stdout, _ = self.popen_test(self.code_args(cddl), exp_retcode=1)
                self.assertIn(
                    f"CDDL parsing error:\n{self.error(type_name)}\n",
                    stdout.decode("utf-8").replace("\r\n", "\n"),
                )
        for cddl, _, _ in self.accepted:
            with self.subTest(cddl=cddl):
                self.popen_test(self.code_args(cddl))


class TestTstrSizeBytes(PopenTest, TempdTest):
    """.size on a tstr counts UTF-8 bytes, not characters (RFC 8610 3.8.1)."""

    # (size, whether "æ" (2 bytes in UTF-8) fits)
    sizes = (("2", True), ("(2..3)", True), ("1", False), ("(0..1)", False), ("3", False))

    def test_validate(self):
        for size, valid in self.sizes:
            with self.subTest(size=size):
                test = zcbor.DataTranslator.from_cddl(
                    cddl_string=f"foo = tstr .size {size}", default_max_qty=16
                ).my_types["foo"]
                if valid:
                    self.assertTrue(test.validate_obj("æ"))
                    self.assertTrue(test.validate_str(cbor2.dumps("æ")))
                else:
                    with self.assertRaises(zcbor.CddlValidationError):
                        test.validate_obj("æ")

    def test_validate_cli(self):
        cddl_path = self.tempd / "test.cddl"
        for size, valid in self.sizes:
            cddl_path.write_text(f"foo = tstr .size {size}\n", encoding="utf-8")
            for input_as, data in (("json", b'"\\u00e6"'), ("cborhex", b"62c3a6")):
                with self.subTest(size=size, input_as=input_as):
                    self.popen_test(
                        ["zcbor", "validate", "-c", cddl_path, "-t", "foo", "-i", "-"]
                        + ["--input-as", input_as],
                        data,
                        exp_retcode=0 if valid else 1,
                    )

    def test_literal_size(self):
        for cddl in ('"\\u00e6"', '"æ"', "'\\u00e6'"):
            self.assertEqual(2, cp_from_cddl(f"foo = {cddl}").my_types["foo"].size, cddl)

    def test_literal_lone_surrogate(self):
        """UTF-8 can't encode a lone surrogate, so a literal with one is an error."""
        for cddl, surrogate in (
            (r'foo = ["\ud800"]', "d800"),
            (r'foo = "a\u{dc00}"', "dc00"),
            (r"foo = '\U0000d800'", "d800"),
            (r'foo = "\udc00\ud800"', "dc00"),
            (r'foo = {"\ud800" => int}', "d800"),
            (r'foo = [? bar: tstr .default "\ud800"]', "d800"),
            (r'foo = tstr .size 1 .eq "\ud800"', "d800"),
            (r'foo = "\\uD83D\uDE00"', "de00"),
        ):
            with self.subTest(cddl=cddl):
                with self.assertRaisesRegex(
                    zcbor.CddlParsingError,
                    rf"^String literal .* isn't valid Unicode, since it contains the lone "
                    rf"surrogate \\u{surrogate}\.$",
                ):
                    cp_from_cddl(cddl)

    def test_validate_lone_surrogate(self):
        """A string from JSON or YAML can contain a lone surrogate, which isn't a valid tstr."""
        for cddl in ("foo = tstr", "foo = tstr .size 3"):
            test = zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=16)
            with (
                self.subTest(cddl=cddl),
                self.assertRaisesRegex(
                    zcbor.CddlValidationError,
                    r"isn't valid Unicode, since it contains the lone surrogate",
                ),
            ):
                test.my_types["foo"].validate_obj("a\udc00")

        cddl_path = self.tempd / "test.cddl"
        cddl_path.write_text("foo = tstr .size 3\n", encoding="utf-8")
        for input_as in ("json", "yaml"):
            with self.subTest(input_as=input_as):
                _, stderr = self.popen_test(
                    ["zcbor", "validate", "-c", cddl_path, "-t", "foo", "-i", "-"]
                    + ["--input-as", input_as],
                    b'"\\ud800"',
                    exp_retcode=1,
                )
                self.assertIn(b"isn't valid Unicode, since it contains the lone surrogate", stderr)


class TestEmptyRange(PopenTest, TempdTest):
    """Empty ranges are valid CDDL, and match no value (RFC 8610 2.2.2.1)."""

    # (CDDL, values that would match without the bound that makes it empty)
    empty = (
        ("uint .ge 3 .le 2", (2, 3)),
        ("10..0", (0, 5, 10)),
        ("5...5", (5,)),
        ("-5..-10", (-5, -10)),
        ("int .size 1 .ge 200", (127, 200)),
        ("uint .gt 3 .lt 4", (3, 4)),
        ("uint .lt 0", (0,)),
        ("nint .gt -1", (-1,)),
        ("1.5..0.5", (0.5, 1.5)),
        ("3.0...3.0", (3.0,)),
        ("float .gt 1 .le 1", (1.0,)),
        ("uint .gt 18446744073709551615", (2**64 - 1,)),
        ("int .lt -18446744073709551616", (-(2**64),)),
        ("nint .lt -18446744073709551616", (-(2**64),)),
    )

    @staticmethod
    def warning(cddl):
        return f"test: '{cddl}' can't match any value (the range is empty)."

    def test_empty(self):
        for cddl, values in self.empty:
            with self.subTest(cddl=cddl):
                with self.assertWarnsRegex(zcbor.CddlWarning, f"^{escape(self.warning(cddl))}$"):
                    test = zcbor.DataTranslator.from_cddl(
                        cddl_string=f"test = [{cddl}]", default_max_qty=16
                    ).my_types["test"]
                for value in values:
                    with self.assertRaises(zcbor.CddlValidationError):
                        test.validate_obj([value])

    def test_not_empty(self):
        for cddl, value in (
            ("uint .gt 3 .lt 5", 4),
            ("5..5", 5),
            ("-10..-5", -7),
            ("uint .lt 1", 0),
            ("nint .ge -1", -1),
            ("1.5..1.5", 1.5),
            ("float .gt 1 .lt 2", 1.5),
            ("uint .ge 18446744073709551615", 2**64 - 1),
        ):
            with self.subTest(cddl=cddl):
                with warnings.catch_warnings():
                    warnings.simplefilter("error", zcbor.CddlWarning)
                    test = zcbor.DataTranslator.from_cddl(
                        cddl_string=f"test = [{cddl}]", default_max_qty=16
                    ).my_types["test"]
                self.assertTrue(test.validate_obj([value]))

    def test_empty_cli(self):
        cddl_path = self.tempd / "test.cddl"
        cddl_path.write_text("test = [a: uint .ge 3 .le 2, b: 10..0]\n", encoding="utf-8")
        _, stderr = self.popen_test(
            ["zcbor", "code", "-c", cddl_path, "-d", "-e", "-t", "test"]
            + ["--output-cmake", self.tempd / "x.cmake"]
        )
        stderr = stderr.decode("utf-8").replace("\r\n", "\n")
        for cddl in ("a: uint .ge 3 .le 2", "b: 10..0"):
            self.assertIn(f"warning: {self.warning(cddl)}\n", stderr)


class TestDefines(PopenTest, TempdTest):
    def test_shared_header_is_mode_independent(self):
        """The shared type header must be identical for separate encode and decode runs."""
        p_cddl = self.tempd / "shared.cddl"
        p_types = self.tempd / "shared_types.h"
        p_cddl.write_text(
            "One = 1\n"
            "Root = [items: [* uint], ? value: uint .default 5, outside: One,\n"
            "        choice: ((one_choice: One) / (two_choice: 2))]\n",
            encoding="utf-8",
        )
        common_args = [
            "zcbor",
            "code",
            "--cddl",
            p_cddl,
            "-t",
            "Root",
            "--defines",
            "--output-h-types",
            p_types,
        ]
        type_headers = {}
        for mode in ("encode", "decode"):
            self.popen_test(
                common_args
                + [
                    f"--{mode}",
                    "--output-c",
                    self.tempd / f"shared_{mode}.c",
                    "--output-h",
                    self.tempd / f"shared_{mode}.h",
                ]
            )
            type_headers[mode] = p_types.read_text(encoding="utf-8")

        self.assertEqual(type_headers["encode"], type_headers["decode"])
        self.assertIn("#define ROOT_MAX_COUNT (4)", type_headers["encode"])
        self.assertIn("#define ROOT_VALUE_DEFAULT_VAL (5)", type_headers["encode"])
        self.assertIn("Root_choice_one_choice_c = ONE_UINT1_VAL", type_headers["encode"])
        self.assertIn("Root_choice_two_choice_c = ROOT_CHOICE_TWO_CHOICE_VAL", type_headers["encode"])

    def test_union_default(self):
        """A union with .default gets no DEFAULT_VAL #define, but its default member keeps its
        VAL #define."""
        p_cddl = self.tempd / "union_default.cddl"
        p_types = self.tempd / "union_default_types.h"
        p_cddl.write_text(
            r"""S = "y"
Root = [
  ? esc: ("\n" / "x") .default "\n",
  ? plain: ("w" / "x") .default "x",
  ? ref: (S / "x") .default "y",
  ? int: (1 / 2) .default 2,
]
""",
            encoding="utf-8",
        )
        self.popen_test(
            ["zcbor", "code", "--cddl", p_cddl, "-t", "Root", "--decode", "--defines"]
            + ["--output-c", self.tempd / "union_default.c"]
            + ["--output-h", self.tempd / "union_default.h"]
            + ["--output-h-types", p_types]
        )
        types_h = p_types.read_text(encoding="utf-8")
        self.assertNotIn("_DEFAULT_VAL", types_h)
        self.assertIn(r'#define ROOT_ESC_N_TSTR_VAL ("\n")', types_h)
        self.assertIn('#define ROOT_PLAIN_X_TSTR_VAL ("x")', types_h)
        self.assertIn('#define S_Y_TSTR_VAL ("y")', types_h)
        self.assertIn("#define ROOT_INT_UINT2_VAL (2)", types_h)


class TestAnyWarning(PopenTest, TempdTest):
    def test_any_warning(self):
        """Generating code for any gives a warning, once per element (#432)."""
        p_cddl = self.tempd / "any.cddl"
        p_cddl.write_text("Pet = [name: tstr, missing: any, also_missing: cbor-any]\n", encoding="utf-8")
        _, stderr = self.popen_test(
            ["zcbor", "code", "-c", p_cddl, "-t", "Pet", "-d", "-e"]
            + ["--output-c", self.tempd / "any.c", "--output-h", self.tempd / "any.h"]
        )
        msg = (
            ": any is not fully supported in generated code. Decoding skips it, encoding writes nil, "
            "and the struct has no member for it."
        )
        self.assertEqual(
            sorted(f"warning: {name}{msg}" for name in ("Pet_missing", "cbor_any")),
            sorted(line for line in stderr.decode("utf-8").splitlines() if line),
        )


class TestUnreachableChoiceWarning(PopenTest, TempdTest):
    """Choices are tried in order (RFC 8610 Appendix A), so an alternative that can match nothing
    makes the alternatives after it unreachable."""

    msg = (
        "{}: the choice alternative '{}' can match nothing, so the alternatives after it are "
        "never matched (CDDL choices are tried in order)."
    )

    def choice_warnings(self, cddl_str):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            zcbor.DataTranslator.from_cddl(cddl_string=cddl_str, default_max_qty=16)
        return [str(x.message) for x in w if x.category is zcbor.CddlWarning]

    def test_warning(self):
        for cddl_str, name, alternative in (
            ("Opt = {(? 3 => uint) // (4 => bool)}", "Opt", "(? 3 => uint)"),
            ("OptList = [? (7, uint) // (8, bool)]", "OptList", "? (7, uint)"),
            ("OptFirst = {? (1 => uint) // (2 => bool)}", "OptFirst", "? (1 => uint)"),
            (
                "OptGroup = {(? 9 => uint, ? 10 => int) // (11 => bool)}",
                "OptGroup",
                "(? 9 => uint, ? 10 => int)",
            ),
            ("OptUint = [(? uint) // int]", "OptUint", "(? uint)"),
            ("Empty = [() // int]", "Empty", "()"),
            ("Ref = [Opt // int]\nOpt = (? uint)", "Ref", "Opt"),
            ("TypeChoice = int / Opt / bool\nOpt = (? uint)", "TypeChoice", "Opt"),
            ("Three = [int // (* uint) // bool // tstr]", "Three", "(* uint)"),
        ):
            with self.subTest(cddl_str):
                self.assertEqual([self.msg.format(name, alternative)], self.choice_warnings(cddl_str))

    def test_long_alternative(self):
        """Long alternatives are shortened."""
        cddl_str = "Long = {(? 1 => uint, ? 2 => uint, ? 3 => uint, ? 4 => uint) // (5 => bool)}"
        self.assertEqual(
            [self.msg.format("Long", "(? 1 => uint, ? 2 => uint, ? 3 => uint, ? 4 => ...")],
            self.choice_warnings(cddl_str),
        )

    def test_no_warning(self):
        for cddl_str in (
            "Last = {(5 => uint) // (* 6 => bool)}",
            "NoneEmpty = [(1, uint) // (2, ? bool) // int]",
            "OptUnion = [? (uint // bool)]",
            "OptTypeChoice = [? int / bool]",
            "Keyed = {(3 => Opt) // (4 => bool)}\nOpt = (? uint)",
            "Tagged = [#6.10(Opt) // int]\nOpt = (? uint)",
            "Recursive = (? int, Recursive) // int",
        ):
            with self.subTest(cddl_str):
                self.assertEqual([], self.choice_warnings(cddl_str))

    def test_recursive(self):
        """A type that is part of a recursion, but can be empty through another alternative."""
        cddl_str = "Top = A // int\nA = B / C\nB = A\nC = (? uint)"
        self.assertEqual(
            [self.msg.format("Top", "A"), self.msg.format("A", "B")], self.choice_warnings(cddl_str)
        )

    def test_shared_references(self):
        """Types that are referenced many times are not checked again for each reference, which
        would take exponential time here."""
        cddl_str = "T0 = uint\n" + "\n".join(f"T{i} = T{i - 1} / T{i - 1}" for i in range(1, 41))
        self.assertEqual([], self.choice_warnings(cddl_str))

    def test_prelude(self):
        """The prelude, which from_cddl() includes by default, has no unreachable choices."""
        self.assertEqual([], self.choice_warnings(""))

    def test_cli_warning(self):
        p_cddl = self.tempd / "choice.cddl"
        p_cddl.write_text("Choice = [(? uint) // int]\n", encoding="utf-8")
        _, stderr = self.popen_test(
            ["zcbor", "validate", "-c", p_cddl, "-t", "Choice", "-i", "-", "--input-as", "json"],
            b"[]",
        )
        self.assertEqual(
            ["warning: " + self.msg.format("Choice", "(? uint)")],
            [line for line in stderr.decode("utf-8").splitlines() if line.startswith("warning:")],
        )


class TestCanonical(PopenTest):
    canonical_cddl = """
        Dict = {+tstr => int}
        Canonical = [
            num: float,
            map: {
                +int => tstr
            },
            cbor_bstr: bstr .cbor Dict
        ]
    """

    test_yaml = b"""
        [
            1.5,
            {2: "two", 1: "one"},
            {"zcbor_bstr": {"two": 2, "one": 1}},
        ]
    """

    # fmt: off
    expected_payload = bytes((
        0x83,
            0xfb, 0x3f, 0xf8, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
            0xA2,
                0x02, 0x63, ord('t'), ord('w'), ord('o'),
                0x01, 0x63, ord('o'), ord('n'), ord('e'),
            0x4B, 0xA2,
                0x63, ord('t'), ord('w'), ord('o'), 0x02,
                0x63, ord('o'), ord('n'), ord('e'), 0x01,
        )
    )

    expected_payload_canonical = bytes((
        0x83,
            0xf9, 0x3e, 0x00,
            0xA2,
                0x01, 0x63, ord('o'), ord('n'), ord('e'),
                0x02, 0x63, ord('t'), ord('w'), ord('o'),
            0x4B, 0xA2,
                0x63, ord('o'), ord('n'), ord('e'), 0x01,
                0x63, ord('t'), ord('w'), ord('o'), 0x02,
        )
    )
    # fmt: on

    def test_canonical(self):
        cddl = zcbor.DataTranslator.from_cddl(
            cddl_string=self.canonical_cddl, default_max_qty=16
        ).my_types["Canonical"]

        out = cddl.from_yaml(self.test_yaml, yaml_compat=True)
        out_canon = cddl.from_yaml(self.test_yaml, yaml_compat=True, canonical=True)
        self.assertEqual(self.expected_payload, out)
        self.assertEqual(self.expected_payload_canonical, out_canon)

    def test_canonical_cli(self):
        # Must have delete=False because of permission error on Windows.
        # Cannot use delete_on_close because it is not present in Python 3.11 and earlier.
        try:
            with NamedTemporaryFile(mode="w", delete=False) as fc:
                fc.write(self.canonical_cddl)
                fc.flush()
                args = [
                    "zcbor",
                    "convert",
                    "-c",
                    fc.name,
                    "-i",
                    "-",
                    "--input-as",
                    "yaml",
                    "-o",
                    "-",
                    "-t",
                    "Canonical",
                    "--yaml-compatibility",
                ]
                out, _ = self.popen_test(args, self.test_yaml, exp_retcode=0)
                out_canon, _ = self.popen_test(
                    args + ["--output-canonical"], self.test_yaml, exp_retcode=0
                )

                args[args.index("yaml")] = "cborhex"
                out2, _ = self.popen_test(
                    args, bytes(self.expected_payload.hex(), encoding="utf-8"), exp_retcode=0
                )
                out_canon2, _ = self.popen_test(
                    args + ["--output-canonical"],
                    bytes(self.expected_payload.hex(), encoding="utf-8"),
                    exp_retcode=0,
                )

        finally:
            Path(fc.name).unlink()

        self.assertEqual(self.expected_payload, out)
        self.assertEqual(self.expected_payload_canonical, out_canon)
        self.assertEqual(self.expected_payload, out2)
        self.assertEqual(self.expected_payload_canonical, out_canon2)


class TestExceptions(TestCase):
    def do_test_exception(self, cddl_string, **kwargs):
        with self.assertRaises(zcbor.CddlParsingError) as cm:
            zcbor.CodeGenerator.from_cddl(
                cddl_string=cddl_string,
                mode="decode",
                entry_type_names=["test"],
                default_bit_size=32,
                **kwargs,
            )
        return cm.exception

    def test_exception_formatting(self):
        failing_cddl_string = 'test = [foo: .size 3 "bar"] // int'
        expected_error = """
CDDL parsing error:
Cannot have .size before type
  while parsing CDDL: '.size 3 "bar"'
  while parsing CDDL: 'foo: .size 3 "bar"'
  while parsing CDDL: '[foo: .size 3 "bar"]'
  while parsing CDDL: '[foo: .size 3 "bar"] // int'
  while parsing type test""".strip()
        self.assertEqual(
            expected_error, zcbor.format_parsing_error(self.do_test_exception(failing_cddl_string))
        )

    def test_duplicate_type(self):
        exc = self.do_test_exception("foo = 1\nfoo = 2")
        self.assertEqual("Duplicate CDDL type found: foo", str(exc))

    def test_duplicate_type(self):
        exc = self.do_test_exception("foo = 1\nfoo = 2")
        self.assertEqual("Duplicate CDDL type found: foo", str(exc))

    def test_double_type(self):
        exc = self.do_test_exception("foo = uint int")
        self.assertEqual("Cannot have two types: UINT, INT", str(exc))

    def test_default_type(self):
        exc = self.do_test_exception("foo = ?nil .default 1")
        self.assertEqual("zcbor does not support .default values for the NIL type", str(exc))

    def test_default_quant(self):
        exc = self.do_test_exception("foo = *uint .default 1")
        self.assertEqual("zcbor currently supports .default only with the ? quantifier.", str(exc))

    def test_default_type_match(self):
        exc = self.do_test_exception("foo = ?bstr .default 1")
        self.assertEqual(
            "Type of .default value does not match type of element. (BSTR != UINT)", str(exc)
        )

    def test_label(self):
        exc = self.do_test_exception("foo = uint bar:")
        self.assertEqual("Cannot have two types: UINT, OTHER", str(exc))

    def test_quantifier_placement(self):
        exc = self.do_test_exception("foo = uint +")
        self.assertEqual("Cannot have quantifier after type: +", str(exc))

    def test_size_placement(self):
        exc = self.do_test_exception("foo = .size 2 uint")
        self.assertEqual("Cannot have .size before type", str(exc))

    def test_size_type(self):
        exc = self.do_test_exception("foo = nil .size 2")
        self.assertEqual(".size cannot be applied to NIL", str(exc))

    def test_size_type(self):
        exc = self.do_test_exception("foo = nil .size 2..4")
        self.assertEqual(".size cannot be applied to NIL", str(exc))

    def test_size_value(self):
        exc = self.do_test_exception("foo = int .size 9")
        self.assertEqual("Integers must have size from 0 to 8, not 9.", str(exc))

    def test_max_size(self):
        exc = self.do_test_exception("foo = int .size 10")
        self.assertEqual("Integers must have size from 0 to 8, not 10.", str(exc))

    def test_cbor_bstr(self):
        exc1 = self.do_test_exception("foo = tstr .cbor int")
        exc2 = self.do_test_exception("foo = tstr .cborseq int")
        self.assertEqual(".cbor and .cborseq must be used with bstr.", str(exc1))
        self.assertEqual(".cbor and .cborseq must be used with bstr.", str(exc2))

    def test_bits_int(self):
        exc = self.do_test_exception("foo = int .bits bar")
        self.assertEqual(".bits must be used with uint.", str(exc))

    def test_duplicate_key(self):
        exc = self.do_test_exception("foo = 1 => 2 => tstr")
        self.assertEqual("Cannot have two keys: //UINT1 and //UINT2", str(exc))

    def test_group_key(self):
        exc = self.do_test_exception("foo = (1, 2) => tstr")
        self.assertEqual(
            "A key cannot be a group because it might represent more than 1 type.", str(exc)
        )

    def test_list_key(self):
        exc = self.do_test_exception("foo = [1 => tstr]")
        self.assertRegex(
            str(exc),
            rf"""LIST\[\n? +\(//UINT1\) => TSTR(,\n)? *]\r?\nList member\(s\) cannot have key: \[\(//UINT1\) => TSTR] pointing to \[]""",
        )

    def test_multiple_keys(self):
        exc = self.do_test_exception("foo = 1 => (2 => tstr)")
        self.assertEqual("Element already has key.", str(exc))

    def test_unknown_type(self):
        exc = self.do_test_exception("foo = bar")
        self.assertEqual("Unknown type: bar", str(exc))
        for cddl_string in (
            "foo = [bar]",
            "foo = [baz: bar]",
            "foo = {baz: bar}",
            "foo = {bar => uint}",
            "foo = [baz: [qux: {quux: bar}]]",
            "foo = bar / uint",
            "foo = #6.0(bar)",
            "foo = bstr .cbor bar",
            "foo = bstr .size bar",
            "foo = uint .gt bar",
            "foo = [?baz: uint .default bar]",
            "foo = 1..bar",
            "foo = bar...1",
            "foo = bstr .size (1..bar)",
            "foo = 1..Max\nMax = bar",
        ):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string)
                self.assertEqual("Unknown type: bar", str(exc))

        # The notes name the range bound, and each type whose value was needed for it.
        bound_notes = [
            "  while parsing range bound Max",
            "  while parsing CDDL: '1..Max'",
            "  while parsing CDDL: 'baz: 1..Max'",
            "  while parsing CDDL: '[baz: 1..Max]'",
            "  while parsing type foo",
        ]
        for cddl_string, exp_notes in (
            ("foo = [baz: 1..bar]", [n.replace("Max", "bar") for n in bound_notes]),
            ("foo = [baz: 1..Max]\nMax = bar", ["  while resolving type Max"] + bound_notes),
            ("Max = bar\nfoo = [baz: 1..Max]", ["  while resolving type Max"] + bound_notes),
            (
                "foo = [baz: 1..Max]\nMax = Max2\nMax2 = bar",
                ["  while resolving type Max2", "  while resolving type Max"] + bound_notes,
            ),
            (
                "foo = [baz: 1..Max]\nMax = 1..bar",
                [
                    "  while parsing range bound bar",
                    "  while parsing CDDL: '1..bar'",
                    "  while parsing type Max",
                ]
                + bound_notes,
            ),
            (
                "flags = &(a: 1, b: 1..bar)\nfoo = uint .bits flags",
                [
                    "  while parsing range bound bar",
                    "  while parsing CDDL: '1..bar'",
                    "  while parsing CDDL: 'b: 1..bar'",
                    "  while parsing CDDL: 'a: 1, b: 1..bar'",
                    "  while parsing CDDL: '(a: 1, b: 1..bar)'",
                    "  while parsing CDDL: '&(a: 1, b: 1..bar)'",
                    "  while parsing control group flags",
                ],
            ),
        ):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string)
                self.assertEqual(
                    "\n".join(["CDDL parsing error:", "Unknown type: bar"] + exp_notes),
                    zcbor.format_parsing_error(exc),
                )

    def test_unknown_prelude_type(self):
        exc = self.do_test_exception("foo = {creation: tdate}", prelude=False)
        self.assertEqual(
            "Unknown type: tdate (tdate is defined in the CDDL prelude, which was left out with "
            "--no-prelude or prelude=False)",
            str(exc),
        )
        exc = self.do_test_exception("foo = {creation: tdate}\nbar = baz")
        self.assertEqual("Unknown type: baz", str(exc))
        for cddl_string in ("foo = 1..tdate", "foo = 1..Max\nMax = tdate"):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string, prelude=False)
                self.assertIn("Unknown type: tdate (tdate is defined in the CDDL prelude", str(exc))

    def test_control_group_as_type(self):
        for cddl_string in (
            "colors = &(red: 1, blue: 2)\nfoo = [c: colors]",
            "colors = &(red: 1)\nfoo = {c: colors}",
            "colors = &(red: 1)\nfoo = 1..colors",
            "foo = 1..colors\ncolors = &(red: 1)",
            "foo = 1..Max\nMax = colors\ncolors = &(red: 1)",
        ):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string)
                self.assertEqual(
                    "colors is a choice from group (&(...)), which zcbor only supports with .bits, "
                    "not as a type.",
                    str(exc),
                )

    def test_unknown_bits(self):
        exc = self.do_test_exception("foo = uint .bits bar")
        self.assertEqual("Unknown control group: bar", str(exc))
        exc = self.do_test_exception("bar = uint\nfoo = uint .bits bar")
        self.assertEqual(".bits must reference a control group (&(...)), but bar is a type.", str(exc))

    def test_unknown_type_in_control_group(self):
        for cddl_string, name in (
            ("test = uint\nflags = &(missing)", "missing"),
            ("flags = &(missing)\ntest = uint .bits flags", "missing"),
            ("test = uint\nflags = &(a: 1, b: x)", "x"),
        ):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string)
                self.assertEqual(f"Unknown type: {name}", str(exc))
                self.assertIn(
                    "while checking references in control group flags",
                    zcbor.format_parsing_error(exc),
                )

    def test_unknown_entry_type(self):
        with self.assertRaises(zcbor.CddlParsingError) as cm:
            zcbor.CodeGenerator.from_cddl(
                cddl_string="foo = uint", mode="decode", entry_type_names=["foo", "Nope"]
            )
        self.assertEqual("Unknown entry type: Nope", str(cm.exception))

    def test_ambiguous_any(self):
        exc = self.do_test_exception("foo = [*any, 1]")
        self.assertEqual(
            "ambiguous quantity of 'any' is not supported in list, except as last element: */ANY",
            str(exc),
        )

    def test_control_group_member_type(self):
        exc = self.do_test_exception("foo = &(1, int)")
        self.assertEqual("int in control group foo must be a literal bit number from 0 to 63.", str(exc))

    def test_repeated_bit_number(self):
        for cddl_string, message in (
            (
                "test = uint .bits f\nf = &(a: 0, b: 0, c: 2)",
                "a and b in control group f both have bit number 0.",
            ),
            (
                "test = uint .bits my-f\nmy-f = &(a: 1, b: 2, 2)",
                "b and 2 in control group my-f both have bit number 2.",
            ),
        ):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string)
                self.assertEqual(message, str(exc))

    def test_bit_number_range(self):
        for cddl_string in (
            "test = [? foo: uint .bits f .default 0]\nf = &(a: 18446744073709551615)",
            "test = uint .bits f\nf = &(a: 64)",
        ):
            with self.subTest(cddl_string=cddl_string):
                exc = self.do_test_exception(cddl_string)
                self.assertEqual(
                    "a in control group f must be a literal bit number from 0 to 63.", str(exc)
                )
        render_code("test = uint .bits f\nf = &(a: 63)").render_c_file("test.h", "decode")

    def test_float_size(self):
        exc = self.do_test_exception("foo = float .size 2..9")
        self.assertEqual("Floats must have 2, 4 or 8 bytes of precision.", str(exc))

    def test_default_type_mismatch(self):
        exc = self.do_test_exception("foo = ?uint .default -1")
        self.assertEqual(
            "Type of .default value does not match type of element. (UINT != NINT)", str(exc)
        )

    def test_default_type_unsupported(self):
        exc = self.do_test_exception("foo = ?[uint] .default 1")
        self.assertEqual("zcbor does not support .default values for the LIST type", str(exc))

    def test_default_union_no_match(self):
        exc = self.do_test_exception("foo = ?(10 / nint / bstr / 'hello1' / \"hello\") .default 'hello'")
        self.assertEqual(".default value does not match any member of the union.", str(exc))

    def test_double_default(self):
        exc = self.do_test_exception("foo = (?uint .default 1) .default 2")
        self.assertEqual("Element already has .default.", str(exc))

    def test_ambigouous_default(self):
        exc = self.do_test_exception("""three_to_four = (3..4)
               foo = ?int .default three_to_four""")
        self.assertEqual(".default cannot have: range.", str(exc))


class TestUnknownTypeCLI(PopenTest, TempdTest):
    def do_test_cli_error(self, cddl_string, cmd_args, exp_error):
        cddl_path = self.tempd / "test.cddl"
        cddl_path.write_text(cddl_string, encoding="utf-8")
        input_path = self.tempd / "input.yaml"
        input_path.write_text("0", encoding="utf-8")
        cmds = {
            "code": [
                "zcbor",
                "code",
                "-c",
                cddl_path,
                "-d",
                "-e",
                "--output-cmake",
                self.tempd / "test.cmake",
            ],
            "validate": ["zcbor", "validate", "-c", cddl_path, "-i", input_path],
        }
        for cmd, args in cmds.items():
            with self.subTest(cmd=cmd):
                stdout, _ = self.popen_test(args + cmd_args, exp_retcode=1)
                self.assertIn(exp_error, stdout.decode("utf-8").replace("\r\n", "\n"))

    def test_unknown_type(self):
        self.do_test_cli_error("foo = [bar]", ["-t", "foo"], "Unknown type: bar")

    def test_unknown_prelude_type(self):
        self.do_test_cli_error(
            "foo = {creation: tdate}",
            ["-t", "foo", "--no-prelude"],
            "Unknown type: tdate (tdate is defined in the CDDL prelude, which was left out with "
            "--no-prelude or prelude=False)",
        )

    def test_control_group_as_type(self):
        self.do_test_cli_error(
            "colors = &(red: 1, blue: 2)\nfoo = [c: colors]",
            ["-t", "foo"],
            "colors is a choice from group (&(...))",
        )

    def test_repeated_bit_number(self):
        self.do_test_cli_error(
            "foo = uint .bits f\nf = &(a: 0, b: 0, c: 2)",
            ["-t", "foo"],
            "CDDL parsing error:\na and b in control group f both have bit number 0.\n",
        )

    def test_unknown_range_bound(self):
        for cddl_string in ("foo = 1..bar", "foo = bstr .size (1..bar)"):
            with self.subTest(cddl_string=cddl_string):
                self.do_test_cli_error(cddl_string, ["-t", "foo"], "Unknown type: bar")

    def test_unknown_entry_type(self):
        self.do_test_cli_error("foo = uint", ["-t", "bar"], "Unknown entry type: bar")

    def test_unknown_prelude_entry_type(self):
        self.do_test_cli_error(
            "foo = uint",
            ["-t", "tdate", "--no-prelude"],
            "Unknown entry type: tdate (tdate is defined in the CDDL prelude, which was left out "
            "with --no-prelude or prelude=False)",
        )


class TestCodeGeneration(TestCase):
    def do_test_code_generation(self, cddl_string, entry_type_names=["test"], **kwargs):
        return zcbor.CodeGenerator.from_cddl(
            cddl_string=cddl_string,
            mode="decode",
            entry_type_names=entry_type_names,
            default_bit_size=32,
            **kwargs,
        )

    def test_duplicate_declarations(self):
        cddl_string = "test = {int=>[tstr]}"
        res = self.do_test_code_generation(cddl_string).my_types["test"].type_def()
        self.assertEqual(1, len(res))
        self.assertEqual(2, len(res[0]))
        self.assertEqual("struct test", res[0][1])
        self.assertEqual(4, len(res[0][0]))
        self.assertEqual("struct {", res[0][0][0])
        self.assertEqual("\tint32_t test_tstr_l_key;", res[0][0][1])
        self.assertEqual("\tstruct zcbor_string test_tstr_l_tstr;", res[0][0][2])
        self.assertEqual("}", res[0][0][3])

    def test_duplicate_struct_members(self):
        for cddl_string, member in (
            ("test = [x: uint .size 4, x: uint .size 8]", "test_x"),
            ("test = [x: uint, ?x: tstr]", "test_x"),
            ("test = [(x: uint), (x: tstr)]", "test_x"),
            ("test = [uint, uint]", "test_uint"),
            ("test = [*y: [x: uint, x: int]]", "test_y_x"),
        ):
            with self.subTest(cddl=cddl_string):
                test_type = self.do_test_code_generation(cddl_string).my_types["test"]
                with self.assertRaisesRegex(
                    zcbor.CddlParsingError, f"the same C struct member name {member}\\."
                ):
                    test_type.type_def()
        self.do_test_code_generation("test = [x: uint, y: uint]").my_types["test"].type_def()

    def test_no_struct_for_literal_key(self):
        cddl_string = 'test = {? "image" => uint}'
        types = self.do_test_code_generation(cddl_string)
        res = types.my_types["test"].type_def()
        self.assertEqual(1, len(res))
        self.assertEqual("struct test", res[0][1])
        self.assertEqual(4, len(res[0][0]))
        self.assertEqual("struct {", res[0][0][0])
        self.assertEqual("\tuint32_t test_image;", res[0][0][1])
        self.assertEqual("\tbool test_image_present;", res[0][0][2])
        self.assertEqual("}", res[0][0][3])

        entry = types.my_types["test"].value[0]
        self.assertFalse(entry.repeated_type_def_condition())
        # The literal key still has to be matched at runtime, so the entry must keep its
        # own xcoder function even though it no longer needs a struct.
        self.assertTrue(entry.repeated_single_func_impl_condition())

    def test_struct_for_stored_key(self):
        cddl_string = "test = {? int => uint}"
        res = self.do_test_code_generation(cddl_string).my_types["test"].type_def()
        self.assertEqual(2, len(res))
        self.assertEqual("struct test_intuint_r", res[0][1])
        self.assertEqual(4, len(res[0][0]))
        self.assertEqual("struct {", res[0][0][0])
        self.assertEqual("\tint32_t test_intuint_key;", res[0][0][1])
        self.assertEqual("\tuint32_t test_intuint;", res[0][0][2])
        self.assertEqual("}", res[0][0][3])

    def test_backup_for_repeated_keyed_group(self):
        cddl_string = "group1 = 3*3 (uint => tstr, nint => bstr)\ntest = {1*3 group1}"
        types = self.do_test_code_generation(cddl_string)
        entry = types.my_types["test"].value[0]
        self.assertEqual("OTHER", entry.type)

        # The group needs no wrapping struct of its own, ...
        self.assertFalse(entry.repeated_type_def_condition())
        self.assertEqual("struct group1", entry.repeated_type_name())

        # ... but each repetition can still fail partway through, so it must be decoded
        # via its own function and with a backup to rewind to. This is what the
        # GROUP/UNION branch of key_var_condition() is there for; dropping that branch
        # silently turns the multi_decode() below into the variant without a backup.
        self.assertTrue(entry.repeated_single_func_impl_condition())
        self.assertTrue(entry.multi_decode_w_backup_condition())

    def test_default_bit_size(self):
        """The integer type must be wide enough for the .default value."""
        cddl_string = """test = [
            ? a: uint .default 4294967296,
            ? b: int .default -9223372036854775808,
            ? c: int .default 5000000000,
            ? d: int .ge 1 .le 10 .default 5,
            e: {? 1 => int .ge -10 .default 2147483648},
        ]"""
        test = self.do_test_code_generation(cddl_string).my_types["test"]
        a, b, c, d, e = test.value
        self.assertEqual([64, 64, 64, 8], [elem.bit_size() for elem in (a, b, c, d)])
        self.assertEqual(64, e.value[0].bit_size())
        self.assertEqual("4294967296ULL", a.val_define_value("DEFAULT_VAL"))
        self.assertEqual("INT64_MIN", b.val_define_value("DEFAULT_VAL"))
        self.assertEqual("5000000000LL", c.val_define_value("DEFAULT_VAL"))
        self.assertEqual("2147483648LL", e.value[0].val_define_value("DEFAULT_VAL"))
        res = test.type_def()
        self.assertEqual("struct test", res[0][1])
        self.assertEqual(
            [
                "\tuint64_t test_a;",
                "\tint64_t test_b;",
                "\tint64_t test_c;",
                "\tint8_t test_d;",
                "\tint64_t e_uint1int;",
            ],
            [line for line in res[0][0] if not line.endswith("_present;")][1:-1],
        )

        # With a smaller default bit size, the default can also need 16 or 32 bits.
        cddl_string = (
            "test = [? a: nint .default -40000, ? b: uint .default 300, ? c: uint .default 200]"
        )
        test = zcbor.CodeGenerator.from_cddl(
            cddl_string=cddl_string, mode="decode", entry_type_names=["test"], default_bit_size=8
        ).my_types["test"]
        self.assertEqual([32, 16, 8], [elem.bit_size() for elem in test.value])
        self.assertEqual(
            ["\tint32_t test_a;", "\tuint16_t test_b;", "\tuint8_t test_c;"],
            [line for line in test.type_def()[0][0] if not line.endswith("_present;")][1:-1],
        )

    def test_float_range_check_condition1(self):
        cddl_string = "test = ? 1.0..10.0"
        res = self.do_test_code_generation(cddl_string)
        self.assertTrue(res.my_types["test"].range_check_condition())
        self.assertFalse(res.my_types["test"].safe_failable())

    def test_float_range_check_condition2(self):
        cddl_string = "test = ? float .ge 1.0"
        res = self.do_test_code_generation(cddl_string)
        self.assertFalse(res.my_types["test"].safe_failable())

    def test_float_range_check_condition3(self):
        cddl_string = "Foo = float .ge 1.0\ntest = ? Foo"
        res = self.do_test_code_generation(cddl_string)
        self.assertTrue(res.my_types["Foo"].range_check_condition())
        self.assertFalse(res.my_types["test"].safe_failable())

    def test_float_range_optional_uses_present_decode_w_backup(self):
        cddl_string = "test = ? float .ge 1.0"
        res = self.do_test_code_generation(cddl_string)
        code = res.my_types["test"].full_xcode(res_var=res.my_types["test"].full_result_var())
        self.assertIn("zcbor_present_decode_w_backup", code)
        self.assertNotIn("zcbor_float_decode(state", code)

    def test_float_range_union_not_safe_failable(self):
        cddl_string = "test = ? (1.0..5.0 / 6.0..10.0)"
        res = self.do_test_code_generation(cddl_string)
        self.assertFalse(res.my_types["test"].safe_failable())

    def test_range_checks_omitted_at_type_limits(self):
        """Range checks that always pass for the C type give -Wtype-limits warnings."""
        cddl_string = (
            "test = [u8: uint .size 1, u16: uint .le 65535, u8_min: 1..255, i8: -128..127,"
            + " i8_max: -128..100, u16_lt: uint .lt 257, i64: int .ge -0x8000]"
        )
        test = self.do_test_code_generation(cddl_string).my_types["test"]
        code = test.xcode(res_var=test.full_result_var())
        for check in ["<= UINT8_MAX)", "<= UINT16_MAX)", "<= INT8_MAX)", ">= INT8_MIN)"]:
            self.assertNotIn(check, code)
        for check in ["u8_min >= 1)", "i8_max <= 100)", "u16_lt < 257)", "i64 >= INT16_MIN)"]:
            self.assertIn(check, code)

    def test_range_checks_omitted_at_type_limits_with_defines(self):
        """Omitted checks get no #defines either, since editing them would do nothing."""
        cddl_string = (
            "test = [u8: uint .size 1, u0: uint .ge 0, i8: -128..127, g: uint .gt 0,"
            + " s: uint .le 200]"
        )
        test = self.do_test_code_generation(cddl_string, add_defines=True).my_types["test"]
        code = test.xcode(res_var=test.full_result_var())
        defines = [name for name, _ in test.val_defines_recursive()]
        for name in ["TEST_U8_MAX_VAL", "TEST_U0_MIN_VAL", "TEST_I8_MIN_VAL", "TEST_I8_MAX_VAL"]:
            self.assertNotIn(name, code)
            self.assertNotIn(name, defines)
        for name in ["TEST_G_MIN_VAL", "TEST_S_MAX_VAL"]:
            self.assertIn(name, code)
            self.assertIn(name, defines)

    def test_omitted_range_checks_cant_fail(self):
        """Without range checks, an element can't fail after decoding, so it needs no backup."""
        for cddl, exp_safe in [("uint .size 1", True), ("-128..127", True), ("uint .le 200", False)]:
            with self.subTest(cddl=cddl):
                test = self.do_test_code_generation(f"test = [? a: {cddl}]").my_types["test"]
                code = test.full_xcode(res_var=test.full_result_var())
                self.assertEqual(exp_safe, test.value[0].safe_failable())
                self.assertEqual(not exp_safe, "_w_backup" in code)

    def test_exclusive_bounds_bit_size(self):
        """The C type is the smallest that fits the values allowed by exclusive bounds."""
        for cddl, exp_bit_size, exp_checks in [
            ("uint .gt 0xffffffff", 64, 1),
            ("int .gt 0x7fffffff", 64, 1),
            ("int .lt -0x80000000", 64, 1),
            ("uint .gt 0xfffe", 32, 1),
            ("uint .lt 0x100", 8, 0),
            ("uint .lt 0x101", 16, 1),
            ("int .gt -129 .le 127", 8, 0),
            ("int .gt -130 .le 127", 16, 2),
            ("int .gt -1 .lt 128", 8, 1),
            ("int .ge 0 .le 100", 8, 2),
        ]:
            with self.subTest(cddl=cddl):
                test = self.do_test_code_generation(f"test = {cddl}").my_types["test"]
                self.assertEqual(exp_bit_size, test.bit_size())
                self.assertEqual(exp_checks, "".join(test.range_checks("x")).count("(x "))

    def test_range_checks_at_type_limits_exclusive(self):
        """Exclusive bounds at the type limits must be checked, inclusive ones must not."""
        for cddl, exp_check in [
            ("uint .gt 0", "x > 0"),
            ("uint .le 0", "x <= 0"),
            ("uint .lt 1", "x < 1"),
            ("uint .ge 0", None),
            ("uint .lt 255", "x < UINT8_MAX"),
            ("uint .lt 254", "x < 254"),
            ("uint .lt 0xffffffffffffffff", "x < UINT64_MAX"),
            ("uint .ge 0xffffffffffffffff", "x >= UINT64_MAX"),
            ("uint .le 0xffffffffffffffff", None),
            ("uint .gt 0x8000000000000000", "x > 9223372036854775808ULL"),
            ("int .gt -0x8000000000000000", "x > INT64_MIN"),
            ("int .lt 0x7fffffffffffffff", "x < INT64_MAX"),
            ("int .ge -0x8000000000000000", None),
            ("int .le 0x7fffffffffffffff", None),
            ("int .gt -0x80000000", "x > INT32_MIN"),
            ("-0x80...0x7f", "x < INT8_MAX"),
            ("nint .gt -0x8000000000000000", "x > INT64_MIN"),
            ("float .ge -0x8000000000000000", "x >= -9223372036854775808.0"),
            ("float .le 0x7fffffffffffffff", "x <= 9223372036854775807.0"),
        ]:
            with self.subTest(cddl=cddl):
                test = self.do_test_code_generation(f"test = {cddl}").my_types["test"]
                checks = "".join(test.range_checks("x"))
                if exp_check is None:
                    self.assertEqual("", checks)
                else:
                    self.assertIn(f"({exp_check})", checks)

    def test_literals_above_int64_max(self):
        """Decimal literals above INT64_MAX are only valid C with an unsigned suffix."""
        for cddl, exp_lit in [
            ("uint .eq 0x8000000000000000", "9223372036854775808ULL"),
            ("0xfffffffffffffffe", "18446744073709551614ULL"),
            ("uint .gt 0x8000000000000000", "9223372036854775808ULL"),
            ("uint .le 0xfffffffffffffffe", "18446744073709551614ULL"),
            ("float .le 0x8000000000000000", "9223372036854775808.0"),
            ("float .le 9223372036854775808.0", "9.223372036854776e+18"),
        ]:
            for add_defines in (False, True):
                with self.subTest(cddl=cddl, add_defines=add_defines):
                    test = self.do_test_code_generation(
                        f"test = {cddl}", add_defines=add_defines
                    ).my_types["test"]
                    code = test.full_xcode(res_var=test.full_result_var())
                    defines = "".join(str(d[1]) for d in test.val_defines())
                    self.assertIn(exp_lit, defines if add_defines else code)
                    self.assertNotIn(exp_lit + "ULL", defines + code)

    def test_literal_suffixes(self):
        """Bounds and values get the literal suffixes of their C type, e.g. ULL for uint64_t. Float
        bounds are double literals, also for float32, so they have the same values as in zcbor
        validate."""
        for cddl, exp_check in [
            ("float32 .le 3.5", "<= 3.5"),
            ("float32 .le 5", "<= 5.0"),
            ("float32 .lt 16777217", "< 16777217.0"),  # Not 16777216.0f, as an int converted to float.
            ("float32 .le 2147483647.0", "<= 2147483647.0"),  # Not INT32_MAX.
            ("float32 .ge -0x80000000", ">= -2147483648.0"),
            ("float64 .le 3.5", "<= 3.5"),
            ("int .ge -0x10000000000000", ">= -4503599627370496LL"),
            ("uint .le 0x100000000", "<= 4294967296ULL"),
            ("float .ge -0x8000000000000800", ">= -9223372036854777856.0"),
            ("float32 .le 0x8000000000000000", "<= 9223372036854775808.0"),
        ]:
            for add_defines in (False, True):
                with self.subTest(cddl=cddl, add_defines=add_defines):
                    test = self.do_test_code_generation(
                        f"test = {cddl}", add_defines=add_defines
                    ).my_types["test"]
                    op, exp_lit = exp_check.split()
                    if add_defines:
                        name = "TEST_MIN_VAL" if ">" in op else "TEST_MAX_VAL"
                        self.assertIn((name, exp_lit), test.val_defines())
                    else:
                        self.assertIn(f"(x {exp_check})", "".join(test.range_checks("x")))
        # Values in float types aren't integer macros either.
        test = self.do_test_code_generation("test = float32 .eq 255.0").my_types["test"]
        self.assertIn("255.0f", test.full_xcode(res_var=test.full_result_var()))
        self.assertNotIn("UINT8_MAX", test.full_xcode(res_var=test.full_result_var()))
        # Only numbers get suffixes.
        test = self.do_test_code_generation('test = "18446744073709551616"').my_types["test"]
        self.assertIn('"18446744073709551616"', test.full_xcode(res_var=test.full_result_var()))
        self.assertNotIn("ULL", test.full_xcode(res_var=test.full_result_var()))

    def test_transparent_list_decodes_into_result_directly(self):
        """Transparent LIST wrappers should decode into (*result), not a named field."""
        test = self.do_test_code_generation("test = [val: int]").my_types["test"]
        code = test.xcode(res_var=test.full_result_var())
        self.assertIn("zcbor_int32_decode(state, (&(*result)))", code)
        self.assertNotIn("(*result).test", code)

    def test_opaque_list_calls_child_decode_function(self):
        """A LIST wrapping a multi-member GROUP should call the child decoder on (*result)."""
        cddl_string = "Inner = (a: int, b: int)\ntest = [Inner]"
        test = self.do_test_code_generation(cddl_string).my_types["test"]
        code = test.xcode(res_var=test.full_result_var())
        self.assertIn("decode_Inner(state, (&(*result)))", code)

    def test_unordered_map_codegen_uses_map_search(self):
        """Unordered map decode must generate zcbor_unordered_map_search without error."""
        cddl_string = p_unordered_map.read_text(encoding="utf-8")
        res = self.do_test_code_generation(
            cddl_string, entry_type_names=["UnorderedMap1"], unordered_maps=True
        )
        unordered_map1 = res.my_types["UnorderedMap1"]
        code = unordered_map1.xcode(res_var=unordered_map1.full_result_var())
        self.assertIn("zcbor_unordered_map_search", code)

    def test_unordered_map_backup_when_iteration_leaves_processed(self):
        """In unordered maps, repetitions must restore the map search flags (with a backup) if
        an iteration can fail after marking a map entry as processed, but only then."""
        groups = """
            inner = (uint => tstr)
            union_mid = (1 => uint, 3 => tstr)
            seq = ((1 => uint // 2 => uint), 3 => tstr)
            last_choice = (((6 => uint) // (1 => uint, 3 => tstr)), ? 5 => uint)
            min_two = (2*3 inner, ? 7 => uint)
            opt_tail = ((1 => uint // 2 => uint), ? 3 => uint)
            mid_choice = (((5 => uint) // union_mid // (6 => uint)), ? 8 => uint)
            min_one = (+ inner, ? 7 => uint)
            empty_choice = (((5 => uint) // (6 => uint, (2 => uint // ? 3 => uint))), ? 1 => uint)
        """
        expected = {
            "* seq": True,
            "? seq": True,
            "* last_choice": True,
            "* min_two": True,
            "* opt_tail": False,
            "* mid_choice": False,
            "* min_one": False,
            "* empty_choice": False,
        }
        for member, needs_backup in expected.items():
            with self.subTest(member=member):
                cddl_string = f"test = {{{member}, 9 => bool}}\n{groups}"
                for unordered_maps in (True, False):
                    res = self.do_test_code_generation(cddl_string, unordered_maps=unordered_maps)
                    elem = res.my_types["test"].value[0]
                    # Make sure the backup doesn't come from the element having its own function.
                    self.assertFalse(elem.repeated_single_func_impl_condition())
                    self.assertEqual(
                        needs_backup and unordered_maps, elem.multi_decode_w_backup_condition()
                    )

    def test_unordered_map_empty_containers(self):
        """Empty containers in unordered maps need no flags, and must not break the flag count."""
        cddl_string = "test = {1: int, 2: {}, 3: []}\nEmpty = {}"
        res = self.do_test_code_generation(
            cddl_string, entry_type_names=["test", "Empty"], unordered_maps=True
        )
        # 3 keys in "test", rounded up to whole bytes.
        self.assertEqual("8", res.my_types["test"].num_map_search_flags())
        self.assertEqual("", res.my_types["Empty"].num_map_search_flags())

    def test_unordered_map_codegen_manifest12(self):
        """manifest12.cddl contains an empty map ("unprotected: {}")."""
        entry_types = ["SUIT_Envelope_Tagged", "SUIT_Command_Sequence", "SUIT_Envelope"]
        res = self.do_test_code_generation(
            p_manifest12.read_text(encoding="utf-8"),
            entry_type_names=entry_types,
            unordered_maps=True,
        )
        for entry_type in entry_types:
            self.assertNotEqual("", res.my_types[entry_type].num_map_search_flags())
        envelope = res.my_types["SUIT_Envelope"]
        code = envelope.xcode(res_var=envelope.full_result_var())
        self.assertIn("zcbor_unordered_map_search", code)

    def test_optional_safe_assign_inlines_decode(self):
        """Simple safe optionals should assign present from an inlined primitive decode."""
        test = self.do_test_code_generation("test = ?opt: bool").my_types["test"]
        code = test.full_xcode(res_var=test.full_result_var())
        self.assertTrue(test.safe_failable())
        self.assertIn("test_opt_present = ((zcbor_bool_decode(state", code)
        self.assertNotIn("zcbor_present_decode", code)

    def test_optional_group_present_decode_uses_repeated_function(self):
        """Optionals with a repeated decoder must not inline decode in full_xcode()."""
        test = self.do_test_code_generation("test = ? (a: int, b: int)").my_types["test"]
        self.assertTrue(test.repeated_single_func_impl_condition())
        code = test.full_xcode(res_var=test.full_result_var())
        self.assertIn("ZCBOR_CUSTOM_CAST_FP(decode_repeated_test)", code)
        self.assertNotIn("zcbor_list_start_decode(state)", code)

    def test_safe_failable(self):
        """safe_failable() is true only for elements that can't fail after consuming anything."""
        cases = {
            "bstr .cbor Entry": True,  # Plain zcbor_bstr_decode().
            "bstr .cbor Other": False,  # Consumes the bstr header before decoding the content.
            "* uint": True,  # zcbor_multi_decode() restores the failing iteration.
            "+ uint": True,
            "2* uint": False,  # Can fail after the first iteration.
            "(#6.1(uint) / bool)": True,  # Members are restored, the last is safe.
            "(bool / #6.1(uint))": False,
            "UintBool": True,
            "#6.1(uint)": False,
            "uint .size 1": True,  # No range check, see test_omitted_range_checks_cant_fail.
            "uint .le 200": False,
            "[uint]": False,
            "(tstr // (uint, bool))": False,  # The group can fail after the uint.
        }
        for type_str, expected in cases.items():
            cddl = f"test = [x: {type_str}]\nEntry = [uint]\nOther = [uint]\nUintBool = uint / bool"
            res = self.do_test_code_generation(cddl, entry_type_names=["test", "Entry"])
            elem = res.my_types["test"].value[0]
            self.assertEqual(expected, elem.safe_failable(), type_str)

    def test_optional_assign_calls_repeated_function_when_safe_failable(self):
        """The assign path is not valid when repeated_single_func_impl_condition() is True"""
        test = self.do_test_code_generation("test = ? (uint / bool)").my_types["test"]
        self.assertTrue(test.safe_failable())
        self.assertTrue(test.repeated_single_func_impl_condition())
        code = test.full_xcode(res_var=test.full_result_var())
        self.assertIn("ZCBOR_CUSTOM_CAST_FP(decode_repeated_test)", code)
        self.assertNotIn("zcbor_union_start_code(state)", code)

    def test_comment_parsing_ignores_semicolon_in_string(self):
        """Comments should not be parsed inside strings."""
        cddl_string = """test = "foo;
        bar" ; comment"""
        res = self.do_test_code_generation(cddl_string).my_types["test"]
        self.assertEqual(
            res.value,
            """foo;
        bar""",
        )

    def test_comment_parsing_ignores_quotes_in_comment(self):
        """Comments should not be parsed inside strings."""
        cddl_string = """test = ;"foo"
        "bar" """
        res = self.do_test_code_generation(cddl_string).my_types["test"]
        self.assertEqual(res.value, "bar")


def render_code(cddl_string, mode="decode", entry_type_names=["test"], **kwargs):
    """Generate code for the entry types. Some errors are only found when generating code."""
    cddl_res = zcbor.CodeGenerator.from_cddl(
        cddl_string=cddl_string, mode=mode, entry_type_names=entry_type_names, **kwargs
    )
    return zcbor.CodeRenderer(
        entry_types={mode: [cddl_res.my_types[name] for name in entry_type_names]}, modes=[mode]
    )


class TestDuplicateFuncName(PopenTest, TempdTest):
    def render(self, cddl_string):
        return render_code(cddl_string)

    def get_error(self, cddl_string):
        with self.assertRaises(zcbor.CddlParsingError) as cm:
            self.render(cddl_string)
        return str(cm.exception)

    def test_unlabeled_elements(self):
        error = self.get_error('test = [{1 => "0", 2 => float}, {1 => "1", 2 => float}]')
        self.assertIn(
            "Two different elements get the same C function name decode_repeated_test_map. "
            "Add labels (e.g. [a: {...}, b: {...}]) or rename a type",
            error,
        )

        # Distinct labels fix the error.
        self.render('test = [a: {1 => "0", 2 => float}, b: {1 => "1", 2 => float}]')

    def test_same_label(self):
        error = self.get_error("test = [x: [* uint], x: [* tstr]]")
        self.assertIn("the same C function name decode_repeated_test_x.", error)

    def test_type_names(self):
        error = self.get_error(
            "foo-bar = [uint, tstr]\nfoo_bar = [tstr, uint]\ntest = [foo-bar, foo_bar]"
        )
        self.assertIn("the same C function name decode_repeated_foo_bar.", error)

    def test_cli(self):
        cddl_path = self.tempd / "test.cddl"
        cddl_path.write_text('test = [{1 => "0"}, {1 => "1"}]', encoding="utf-8")
        stdout, _ = self.popen_test(
            [
                "zcbor",
                "code",
                "-c",
                cddl_path,
                "-e",
                "-t",
                "test",
                "--output-cmake",
                self.tempd / "x.cmake",
            ],
            exp_retcode=1,
        )
        self.assertIn(
            "CDDL parsing error:\nTwo different elements get the same C function name "
            "encode_test_map.",
            stdout.decode("utf-8").replace("\r\n", "\n"),
        )


class TestUnicodeEscape(TestCase):
    def test_unicode_escape0(self):
        expected = "Domino's 🁳 + ⌘"
        cddl_res = zcbor.DataTranslator.from_cddl(
            cddl_string=p_corner_cases.read_text(encoding="utf-8"),
            default_max_qty=16,
        )
        cddl = cddl_res.my_types["UnicodeEscapeTstr"]
        test_yaml = safe_dump([expected] * 4)
        cddl.decode_str_yaml(test_yaml)

        test_json = r"""[
            "D\u006fmino's 🁳 + \u2318",
            "Domino's 🁳 + ⌘",
            "Domino's \uD83C\uDC73 + \u2318",
            "Domino's 🁳 + ⌘"
        ]"""

        cddl.from_json(test_json)

    def test_escaped_backslash_eq(self):
        """A .eq string with an escaped backslash matches data with a backslash."""
        bs = "\\"
        for cddl, valid, invalid in (
            (r'foo = tstr .eq "\\n"', bs + "n", "\n"),
            (r'foo = tstr .eq "a\\b"', "a" + bs + "b", "a\b"),
            (r'foo = tstr .eq "\u005cn"', bs + "n", "\n"),
        ):
            with self.subTest(cddl=cddl):
                cddl_res = zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=1)
                cddl_res.my_types["foo"].validate_obj(valid)
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl_res.my_types["foo"].validate_obj(invalid)

    def test_escaped_backslash_size(self):
        """.size counts an escaped backslash in a known string as one byte."""
        bs = "\\"
        for cddl, valid, invalid in (
            (r'foo = "\\n" .size 2', bs + "n", "\n"),
            (r'foo = tstr .size 2 .eq "\\n"', bs + "n", "\n"),
            (r'foo = "a\\b" .size 3', "a" + bs + "b", "a\b"),
        ):
            with self.subTest(cddl=cddl):
                cddl_res = zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=1)
                cddl_res.my_types["foo"].validate_obj(valid)
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl_res.my_types["foo"].validate_obj(invalid)

    def test_escaped_backslash_before_u(self):
        """An escaped backslash followed by u or U is a backslash, not part of a unicode escape."""
        bs = "\\"
        for literal, expected in (
            (r'"\\u00e6"', bs + "u00e6"),
            (r'"\\u{41}"', bs + "u{41}"),
            (r'"\\U00000041"', bs + "U00000041"),
            (r'"\\uD83D\\uDE00"', bs + "uD83D" + bs + "uDE00"),
            (r'"\\\\u00e6"', bs + bs + "u00e6"),
            (r'"\\\u00e6"', bs + "\u00e6"),
            (r"'\\u00e6'", bs + "u00e6"),
            (r'tstr .eq "\\u00e6"', bs + "u00e6"),
            (r'"\\u00e6" .size 6', bs + "u00e6"),
        ):
            with self.subTest(literal=literal):
                cddl_res = zcbor.DataTranslator.from_cddl(
                    cddl_string=f"foo = {literal}", default_max_qty=1
                )
                foo = cddl_res.my_types["foo"]
                self.assertEqual(expected, foo.resolved_value)
                self.assertEqual(len(expected.encode("utf-8")), foo.size)

    def test_escaped_slash(self):
        r"""\/ is a slash, like in JSON (RFC 9682)."""
        for literal, expected in (
            (r'"a\/b"', "a/b"),
            (r"'a\/b'", "a/b"),
            (r'"a\\/b"', r"a\/b"),
        ):
            with self.subTest(literal=literal):
                cddl_res = zcbor.DataTranslator.from_cddl(
                    cddl_string=f"foo = {literal}", default_max_qty=1
                )
                self.assertEqual(expected, cddl_res.my_types["foo"].resolved_value)

    def test_c_literal(self):
        """A string literal in the generated C code has the UTF-8 bytes of the resolved string,
        written so that the C compiler can't read them differently."""
        for literal, c_literal in (
            (r'"a\"b\\c"', r'"a\"b\\c"'),
            (r'"what??="', r'"what?\?="'),
            (r'"a\/b"', r'"a/b"'),
            (r'"\n\t\r\u0000\u001f"', r'"\n\t\r\000\037"'),
            (r'"\n1\t7\r0"', r'"\n1\t7\r0"'),
            (r'"\u00e6Ab"', r'"\303\246Ab"'),
            (r"'\u{41}\u{1b}b'", r'"A\033b"'),
            (r'"\uD83D\uDE00"', r'"\360\237\230\200"'),
        ):
            for mode in ("decode", "encode"):
                with self.subTest(literal=literal, mode=mode):
                    res = zcbor.CodeGenerator.from_cddl(
                        cddl_string=f"test = [{literal}]", mode=mode, entry_type_names=["test"]
                    )
                    renderer = zcbor.CodeRenderer(
                        entry_types={mode: [res.my_types["test"]]}, modes=[mode]
                    )
                    self.assertIn(
                        f"(tmp_str.value = (uint8_t *){c_literal}, "
                        f"tmp_str.len = sizeof({c_literal}) - 1, &tmp_str)",
                        renderer.render_c_file("x.h", mode),
                    )

    def test_surrogate_pairs(self):
        """Escaped surrogate pairs in the whole range D800-DBFF, DC00-DFFF are combined."""
        for escaped, char in (
            (r"\uD800\uDC00", "\U00010000"),
            (r"\ud83d\ude00", "\U0001f600"),
            (r"\uDBFF\uDFFF", "\U0010ffff"),
        ):
            with self.subTest(escaped=escaped):
                cddl_res = zcbor.DataTranslator.from_cddl(
                    cddl_string=f'foo = "{escaped}"', default_max_qty=16
                )
                self.assertEqual(char, cddl_res.my_types["foo"].resolved_value)


class TestFuncPointer(PopenTest, TempdTest):
    def test_func_pointer(self):
        # fmt: off
        self.popen_test(
            [
                "zcbor",
                "code",
                "--cddl", p_corner_cases,
                "-t", "NestedListMap", "NestedMapListMap", "Numbers", "Numbers2", "TaggedUnion",
                "NumberMap", "Strings", "Simple2", "Optional", "Union", "Map", "EmptyMap",
                "Level1", "Range", "ValueRange", "SingleBstr", "SingleInt", "SingleInt2",
                "Unabstracted", "QuantityRange", "DoubleMap", "Floats", "Floats2", "Floats3",
                "Prelude", "CBORBstr", "MapLength", "UnionInt1", "UnionInt2", "Intmax1", "Intmax2",
                "Intmax3", "Intmax4", "InvalidIdentifiers", "Uint64List", "BstrSize",
                "MapUnionPrimAlias", "Keywords", "EmptyContainer", "SingleElemList",
                "Choice1", "Choice2", "Choice3", "Choice4", "Choice5", "OptList",
                "-d", "-e",
                "--output-cmake", self.tempd / "fptr.cmake",
            ]
        )
        # fmt: on

        output_c_e = (self.tempd / "src" / f"fptr_encode.c").read_text()
        output_c_d = (self.tempd / "src" / f"fptr_decode.c").read_text()

        in_macro_re = {
            mode: compile(
                rf"\tbool\(\*\)\(zcbor_state_t \*\, (const )?struct (?P<arg_type>\w+) \*\): +\(\(zcbor_{mode}r_t \*\)func\), \\"
            )
            for mode in ("decode", "encode")
        }
        macro_call_re = r"ZCBOR_CUSTOM_CAST_FP\((?P<func>\w+)\)"
        paren_re = r"(?P<paren>\((?P<item>(?>[^\(\)]+|(?&paren))*)\))"
        func_cast1_re = compile(rf"{macro_call_re}, state, (?P<arg>({paren_re}|[^,\(\)]*))")
        func_cast2_re = compile(rf"{macro_call_re}, sizeof\(states\)")

        def check_file(output_c, mode):
            funcs = set()
            for line in output_c.splitlines():
                in_macro = in_macro_re[mode].fullmatch(line)
                if not in_macro:
                    self.assertFalse(
                        search(rf"\(zcbor_(en|de)coder_t *\)(?!ZCBOR_CUSTOM_CAST_FP)", line),
                        f"Unexpected cast: {line}",
                    )
                    func_cast1 = func_cast1_re.search(line)
                    func_cast2 = func_cast2_re.search(line)
                    if func_cast1 and "#define" not in line:
                        funcs.add((func_cast1.group("func"), "state", func_cast1.group("arg")))
                    if func_cast2:
                        funcs.add(
                            (
                                func_cast2.group("func"),
                                "states",
                                "result" if mode == "decode" else "input",
                            )
                        )
                    if (
                        "ZCBOR_CUSTOM_CAST_FP" in line
                        and not func_cast1
                        and not func_cast2
                        and not "#define" in line
                    ):
                        self.fail(f"Unexpected ZCBOR_CUSTOM_CAST_FP in line: {line}")
            self.assertGreater(len(funcs), 80, f"Too few functions found in {mode} output")
            for f, s, a in funcs:
                self.assertTrue(
                    search(rf"{f}\({s}, {escape(a)}\);", output_c),
                    f"Function {f}({s}, {a}); not found in {mode} output",
                )

        check_file(output_c_d, "decode")
        check_file(output_c_e, "encode")

    def test_func_pointer_no_struct_types(self):
        """Test that ZCBOR_CUSTOM_CAST_FP is defined even when there are no struct types.

        The enums of control groups must not be part of the macro, because enums are compatible
        with integer types, so two of them would make the _Generic() ambiguous."""
        p_cddl = self.tempd / "bits.cddl"
        p_cddl.write_text(
            "Bits1 = uint .bits flags1\nBits2 = uint .bits flags2\n"
            "flags1 = &(a: 0)\nflags2 = &(b: 1)\n",
            encoding="utf-8",
        )
        self.popen_test(
            ["zcbor", "code", "--cddl", p_cddl, "-t", "Bits1", "Bits2", "-d", "-e"]
            + ["--output-cmake", self.tempd / "bits.cmake"]
        )
        for mode in ("decode", "encode"):
            output_c = (self.tempd / "src" / f"bits_{mode}.c").read_text(encoding="utf-8")
            self.assertIn("#define ZCBOR_CUSTOM_CAST_FP(func) ZCBOR_CAST_FP(func)", output_c)


class TestEmptyGroup(PopenTest, TempdTest):
    def test_empty_group_with_bareword_key(self):
        """Test that an empty group definition matching a bareword key does not cause an
        IndexError during code generation (regression test for #539)."""
        p_cddl = self.tempd / "empty_group.cddl"
        p_cddl.write_text("x = ()\nz = ((x: 1) / 2)", encoding="utf-8")
        self.popen_test(
            ["zcbor", "code", "--cddl", p_cddl, "-t", "z", "-d", "-e"]
            + ["--output-cmake", self.tempd / "empty_group.cmake"]
        )


class TestUnusedParameter(PopenTest, TempdTest):
    def test_unused_parameter(self):
        """Test that functions that don't use their result/input parameter mark it as unused."""
        p_cddl = self.tempd / "unused.cddl"
        p_cddl.write_text(
            "EmptyMap = {}\nEmptyList = [()]\nAnyOnly = any\nUsed = [uint]\n", encoding="utf-8"
        )
        self.popen_test(
            ["zcbor", "code", "--cddl", p_cddl, "-t", "EmptyMap", "EmptyList", "AnyOnly", "Used"]
            + ["-d", "-e", "--output-cmake", self.tempd / "unused.cmake"]
        )
        func_re = compile(r"static bool (?P<name>\w+)\(\n[^)]*\)\n\{(?P<body>.*?)\n\}", flags=S)
        for mode, arg in (("decode", "result"), ("encode", "input")):
            output_c = (self.tempd / "src" / f"unused_{mode}.c").read_text(encoding="utf-8")
            funcs = {m["name"]: m["body"] for m in func_re.finditer(output_c)}
            for name in ("EmptyMap", "EmptyList", "AnyOnly"):
                self.assertIn(f"\t(void){arg};", funcs[f"{mode}_{name}"])
            self.assertNotIn(f"(void){arg};", funcs[f"{mode}_Used"])
            self.assertIn(f"(*{arg})", funcs[f"{mode}_Used"])


class TestControlGroups(TestCase):
    def test_single_member(self):
        """Test that control groups with a single member don't cause an exception,

        and that they decode data correctly"""
        cddl_res = zcbor.DataTranslator.from_cddl(
            cddl_string="""
                single_member_cg = &(foo: 3)
                bar = uint .bits single_member_cg
            """,
        )
        cddl = cddl_res.my_types["bar"]
        self.assertEqual(0, cddl.decode_str_yaml("0"))
        self.assertEqual(8, cddl.decode_str_yaml("8"))
        with self.assertRaises(zcbor.CddlValidationError):
            cddl.decode_str_yaml("1")


class TestEmptyGroupInMap(PopenTest, TempdTest):
    cddl_string = """
        empty-group = ()
        empty2 = empty-group
        nested-empty = ((), empty-group)
        keyed-group = ("a" => uint, empty-group)
        Named = {empty-group,}
        Named2 = {"a" => uint, empty-group}
        Indirect = {empty2}
        Nested = {nested-empty}
        KeyedGroup = {keyed-group}
        Inline = {()}
        Inline2 = {"a" => uint, ()}
        List = [empty-group, uint]
    """
    empty_types = ["Named", "Indirect", "Nested", "Inline"]
    keyed_types = ["Named2", "KeyedGroup", "Inline2"]

    def test_validate(self):
        cddl_res = zcbor.DataTranslator.from_cddl(cddl_string=self.cddl_string)
        for name in self.empty_types:
            with self.subTest(name=name):
                cddl = cddl_res.my_types[name]
                self.assertEqual(bytes.fromhex("a0"), cddl.from_yaml("{}"))
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl.from_yaml("{a: 1}")
        for name in self.keyed_types:
            with self.subTest(name=name):
                cddl = cddl_res.my_types[name]
                self.assertEqual(bytes.fromhex("a1616101"), cddl.from_yaml("{a: 1}"))
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl.from_yaml("{}")
        self.assertEqual(bytes.fromhex("8101"), cddl_res.my_types["List"].from_yaml("[1]"))

    def test_code_generation(self):
        cddl_path = self.tempd / "empty_group.cddl"
        cddl_path.write_text(self.cddl_string, encoding="utf-8")
        self.popen_test(
            ["zcbor", "code", "-c", cddl_path, "-d", "-e", "--output-cmake", self.tempd / "eg.cmake"]
            + ["-t"]
            + self.empty_types
            + self.keyed_types
            + ["List"]
        )

    def test_list_member_key(self):
        """Lists still accept empty groups, and still reject members with keys."""
        cddl_res = cp_from_cddl("e = ()\ng = (e, e)\nfoo = [e, g, uint]")
        self.assertEqual(3, len(cddl_res.my_types["foo"].value))
        with self.assertRaisesRegex(zcbor.CddlParsingError, "List member\\(s\\) cannot have key"):
            cp_from_cddl('e = ()\ng = ("a" => uint, e)\nfoo = [e, {g}, "b" => uint]')


class TestPrelude(PopenTest, TempdTest):
    cddl = "T = tdate"

    def test_prelude_api(self):
        my_types = zcbor.DataTranslator.from_cddl(cddl_string=self.cddl).my_types
        my_types["T"].validate_obj(cbor2.CBORTag(0, "2020-02-20T12:00:00Z"))
        with self.assertRaises(zcbor.CddlValidationError):
            my_types["T"].validate_obj("2020-02-20T12:00:00Z")
        cddl_res = zcbor.CodeGenerator.from_cddl(
            cddl_string=self.cddl, mode="decode", entry_type_names=["T"]
        )
        self.assertIn("tdate", cddl_res.my_types)
        with self.assertRaises(zcbor.CddlParsingError):
            zcbor.DataTranslator.from_cddl(cddl_string=self.cddl, prelude=False)
        with self.assertRaises(zcbor.CddlParsingError):
            zcbor.CodeGenerator.from_cddl(
                cddl_string=self.cddl, prelude=False, mode="decode", entry_type_names=["T"]
            )

    def test_prelude_duplicate(self):
        hint = (
            " ({0} is also defined in the CDDL prelude, which is included by default. Pass "
            "prelude=False (CLI: --no-prelude) if your CDDL already includes it.)"
        )
        cddl_with_prelude = self.cddl + "\n" + p_prelude.read_text(encoding="utf-8")
        with self.assertRaises(zcbor.CddlParsingError) as e:
            zcbor.DataTranslator.from_cddl(cddl_string=cddl_with_prelude)
        self.assertEqual("Duplicate CDDL type found: bytes" + hint.format("bytes"), str(e.exception))
        with self.assertRaises(zcbor.CddlParsingError) as e:
            zcbor.CodeGenerator.from_cddl(cddl_string="text = bstr", mode="decode")
        self.assertEqual("Duplicate CDDL type found: text" + hint.format("text"), str(e.exception))
        self.assertIn(
            "tdate",
            zcbor.DataTranslator.from_cddl(cddl_string=cddl_with_prelude, prelude=False).my_types,
        )
        # No hint for types that aren't in the prelude.
        with self.assertRaises(zcbor.CddlParsingError) as e:
            zcbor.DataTranslator.from_cddl(cddl_string="foo = 1\nfoo = 2")
        self.assertEqual("Duplicate CDDL type found: foo", str(e.exception))

    def test_prelude_cli(self):
        p_cddl = self.tempd / "tdate.cddl"
        p_cddl.write_text(self.cddl, encoding="utf-8")
        args = ["zcbor", "validate", "-c", str(p_cddl), "-t", "T", "-i", "-", "--input-as", "yaml"]
        args += ["--yaml-compatibility"]
        data = b'{zcbor_tag: 0, zcbor_tag_val: "2020-02-20T12:00:00Z"}'
        self.popen_test(args, data)
        self.popen_test(args + ["--no-prelude"], data, exp_retcode=1)
        p_cddl.write_text(self.cddl + "\n" + p_prelude.read_text(encoding="utf-8"), encoding="utf-8")
        stdout, _ = self.popen_test(args, data, exp_retcode=1)
        self.assertIn(b"bytes is also defined in the CDDL prelude", stdout)
        self.popen_test(args + ["--no-prelude"], data)


class TestIntValidation(PopenTest, TempdTest):
    def translator(self, cddl, type_name="T"):
        return zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=16).my_types[type_name]

    def assert_valid(self, cddl, *objs):
        for obj in objs:
            with self.subTest(cddl=cddl, obj=obj):
                self.assertTrue(self.translator(cddl).validate_obj(obj))

    def assert_invalid(self, cddl, *objs):
        for obj in objs:
            with self.subTest(cddl=cddl, obj=obj):
                with self.assertRaises(zcbor.CddlValidationError):
                    self.translator(cddl).validate_obj(obj)

    def test_uint_rejects_negative(self):
        self.assert_valid("T = [uint]", [0], [3])
        self.assert_invalid("T = [uint]", [-1], [-3])
        self.assert_invalid("T = [uint .size 1]", [-3])
        self.assert_invalid("T = [uint .le 5]", [-3])
        self.assert_invalid("T = {uint => tstr}", {-1: "a"})

    def test_ints_reject_bool(self):
        for cddl in ("T = [uint]", "T = [int]", "T = [nint]", "T = [-5..5]", "T = [0]", "T = [1]"):
            self.assert_invalid(cddl, [True], [False])
        self.assert_invalid("T = {uint => tstr}", {True: "a"})
        self.assert_valid("T = [int]", [-3], [0], [3])
        self.assert_valid("T = [0]", [0])
        self.assert_valid("T = [1]", [1])

    def test_bool_accepts_bool(self):
        self.assert_valid("T = [bool]", [True], [False])
        self.assert_valid("T = [true]", [True])
        self.assert_valid("T = [any]", [True], [1], [-1])
        self.assert_invalid("T = [bool]", [0], [1])

    def test_int_wrong_type_errors(self):
        for cddl, obj, exp_msg in (
            ("T = uint", -3, "Wrong type (nint) of -3, expected uint"),
            ("T = nint", 3, "Wrong type (uint) of 3, expected nint"),
            ("T = uint", True, "Wrong type (bool) of True, expected uint"),
            ("T = int", False, "Wrong type (bool) of False, expected int"),
            ("T = nint", True, "Wrong type (bool) of True, expected nint"),
        ):
            with self.subTest(cddl=cddl, obj=obj):
                with self.assertRaises(zcbor.CddlValidationError) as e:
                    self.translator(cddl).validate_obj(obj)
                self.assertIn(exp_msg, str(e.exception))

    def test_uint_followed_by_nint(self):
        cddl = "T = [+uint, +nint]"
        self.assert_valid(cddl, [1, 2, -1], [0, -5, -6])
        self.assert_invalid(cddl, [1, 2], [-1])
        decoded = self.translator(cddl).decode_str(cbor2.dumps([1, 2, -1]))
        self.assertEqual([1, 2], decoded.uint)
        self.assertEqual([-1], decoded.nint)

    def test_uint_rejects_negative_cli(self):
        cddl_path = Path(self.tempd, "uint.cddl")
        cddl_path.write_text("T = [uint]", encoding="utf-8")
        args = ["zcbor", "validate", "-c", str(cddl_path), "-t", "T", "-i", "-", "--input-as"]
        self.popen_test(args + ["yaml"], b"[3]")
        self.popen_test(args + ["yaml"], b"[-3]", exp_retcode=1)
        self.popen_test(args + ["yaml"], b"[true]", exp_retcode=1)
        self.popen_test(args + ["cborhex"], b"8122", exp_retcode=1)  # [-3]


class TestBstrValidation(TestCase):
    def test_bstr_literal(self):
        """A bstr literal or .eq value matches data with the same bytes."""
        for cddl, valid, invalid in (
            ("foo = 'ab'", b"ab", b"ac"),
            ("foo = bstr .eq 'ab'", b"ab", b"abc"),
            (r"foo = bstr .eq 'a\\b\u00e6'", "a\\b\u00e6".encode("utf-8"), b"a\bb"),
        ):
            with self.subTest(cddl=cddl):
                cddl_res = zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=1)
                cddl_res.my_types["foo"].validate_obj(valid)
                with self.assertRaises(zcbor.CddlValidationError):
                    cddl_res.my_types["foo"].validate_obj(invalid)


class TestSimpleValueValidation(TestCase):
    def translator(self, cddl):
        return zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=16).my_types["T"]

    def test_simple_value_is_not_a_list(self):
        # cbor2 < 6 decodes simple values to a subclass of tuple.
        for cddl, cbor_hex in (
            ("T = [uint]", "f0"),
            ("T = [*uint]", "f0"),
            ("T = [*uint]", "f8ff"),
            ("T = [a: [*uint]]", "81f0"),
            ("T = {[*uint] => uint}", "a1f001"),
        ):
            with self.subTest(cddl=cddl, cbor_hex=cbor_hex):
                with self.assertRaises(zcbor.CddlValidationError):
                    self.translator(cddl).validate_str(bytes.fromhex(cbor_hex))

    def test_list_accepts_list(self):
        for cddl, cbor_hex in (
            ("T = [uint]", "8110"),
            ("T = [a: [*uint]]", "8180"),
            ("T = {[*uint] => uint}", "a1811001"),
        ):
            with self.subTest(cddl=cddl, cbor_hex=cbor_hex):
                self.assertTrue(self.translator(cddl).validate_str(bytes.fromhex(cbor_hex)))


class TestRangeBoundDefinedLater(PopenTest, TempdTest):
    """Range bounds can name types defined later, including in the prelude, which comes last."""

    def from_cddl(self, cddl):
        cddl_res = zcbor.DataTranslator.from_cddl(cddl_string=cddl, default_max_qty=16)
        zcbor.CodeGenerator.from_cddl(cddl_string=cddl, mode="decode", entry_type_names=["T"])
        return cddl_res.my_types["T"]

    def test_bound_defined_later(self):
        for cddl, valid, invalid in (
            ("T = [1..Max]\nMax = 5", [1, 5], [0, 6]),
            ("T = [Min...10]\nMin = 5", [5, 9], [4, 10]),
            ("T = [1..Max]\nMax = (Five)\nFive = 5", [1, 5], [0, 6]),
            ("T = [-1.5..Max]\nMax = 1.5", [-1.5, 1.5], [-2.0, 2.0]),
            ("T = [bstr .size Sizes]\nSizes = 1..Max\nMax = 3", [b"a", b"abc"], [b"", b"abcd"]),
        ):
            with self.subTest(cddl=cddl):
                my_type = self.from_cddl(cddl)
                for obj in valid:
                    self.assertTrue(my_type.validate_obj([obj]))
                for obj in invalid:
                    with self.assertRaises(zcbor.CddlValidationError):
                        my_type.validate_obj([obj])

    def test_bound_errors(self):
        # exp_notes leaves out the "while parsing CDDL" notes.
        for cddl, exp_msg, exp_notes in (
            (
                "T = 1..tdate",
                "Range value cannot have: tag.",
                ["resolving type tdate", "parsing range bound tdate", "parsing type T"],
            ),
            (
                "T = 1..number",
                "Range value must be one of ('UINT', 'NINT', 'FLOAT'), got UNION.",
                ["resolving type number", "parsing range bound number", "parsing type T"],
            ),
            (
                "T = 1..B\nB = C\nC = number",
                "Range value must be one of ('UINT', 'NINT', 'FLOAT'), got UNION.",
                [
                    "resolving type number",
                    "resolving type C",
                    "resolving type B",
                    "parsing range bound B",
                    "parsing type T",
                ],
            ),
            (
                "T = 1..T",
                "Circular reference: the value of T depends on itself.",
                ["parsing range bound T", "parsing type T"],
            ),
            (
                "T = 1..B\nB = 1..T",
                "Circular reference: the value of T depends on itself.",
                [
                    "parsing range bound T",
                    "parsing type B",
                    "parsing range bound B",
                    "parsing type T",
                ],
            ),
            (
                "T = 1..B\nB = C\nC = B",
                "Circular reference detected when unpacking Range value.",
                ["resolving type C", "resolving type B", "parsing range bound B", "parsing type T"],
            ),
            (
                "T = 1..B\nB = C\nC = 1..B",
                "Circular reference: the value of C depends on itself.",
                [
                    "resolving type B",
                    "parsing range bound B",
                    "parsing type C",
                    "resolving type B",
                    "parsing range bound B",
                    "parsing type T",
                ],
            ),
        ):
            with self.subTest(cddl=cddl):
                with self.assertRaises(zcbor.CddlParsingError) as e:
                    self.from_cddl(cddl)
                self.assertEqual(exp_msg, str(e.exception))
                notes = zcbor.format_parsing_error(e.exception).splitlines()[2:]
                self.assertEqual(
                    [f"  while {n}" for n in exp_notes],
                    [n for n in notes if not n.startswith("  while parsing CDDL: ")],
                )

    def test_cli(self):
        p_cddl = self.tempd / "range.cddl"
        p_cddl.write_text("T = [1..Max]\nMax = 5", encoding="utf-8")
        args = ["zcbor", "validate", "-c", str(p_cddl), "-t", "T", "-i", "-", "--input-as", "yaml"]
        self.popen_test(args, b"[5]")
        self.popen_test(args, b"[6]", exp_retcode=1)
        code_args = ["zcbor", "code", "-c", str(p_cddl), "-t", "T", "-d", "--output-cmake"]
        code_args += [str(self.tempd / "range.cmake")]
        self.popen_test(code_args)
        p_cddl.write_text("T = [1..B]\nB = 1..T", encoding="utf-8")
        stdout, _ = self.popen_test(args, b"[5]", exp_retcode=1)
        self.assertIn(b"Circular reference: the value of T depends on itself.", stdout)


PARSER_CLASSES = (
    (zcbor.CddlParser, {}),
    (zcbor.DataTranslator, {}),
    (zcbor.CodeGenerator, {"mode": "decode", "entry_type_names": ["test"]}),
    (zcbor.CodeGenerator, {"mode": "encode", "entry_type_names": ["test"]}),
)


class TestLargeTags(PopenTest, TempdTest):
    """Generated code supports tags up to UINT32_MAX, CBOR (and DataTranslator) up to 2^64-1."""

    def code_generator(self, cddl_string, mode, **kwargs):
        return zcbor.CodeGenerator.from_cddl(
            cddl_string=cddl_string, mode=mode, entry_type_names=["test"], **kwargs
        )

    def test_max_tag(self):
        for mode, func in (("decode", "zcbor_tag_expect"), ("encode", "zcbor_tag_put")):
            with self.subTest(mode=mode):
                test = self.code_generator("test = #6.4294967295(uint)", mode).my_types["test"]
                code = test.full_xcode(res_var=test.full_result_var())
                self.assertIn(f"{func}(state, 4294967295)", code)

    def test_too_large_tag(self):
        for tag in (2**32, 2**64 - 1):
            t = f"#6.{tag}"
            for cddl_string, kwargs in (
                (f"test = {t}(uint)", {}),
                (f"test = {{foo => uint}}\nfoo = {t}(uint)", {}),
                (f"test = {{foo => uint}}\nfoo = {t}(uint)", {"unordered_maps": True}),
                (f"test = {{1 => {t}(uint)}}", {"unordered_maps": True}),
                (f"test = [{t}(uint) // tstr]", {}),
                (f"test = [* {t}(uint)]", {}),
                (f"test = #6.1({t}(uint))", {}),
                (f"test = bstr .cbor {t}(uint)", {}),
                (f"test = [foo]\nfoo = {t}(uint)", {}),
            ):
                for mode in ("decode", "encode"):
                    with self.subTest(cddl=cddl_string, kwargs=kwargs, mode=mode):
                        with self.assertRaisesRegex(
                            zcbor.CddlParsingError,
                            rf"^Tag {tag} in \w+ is too large for generated code: zcbor only "
                            r"supports tags up to 4294967295 \(UINT32_MAX\)\.$",
                        ):
                            render_code(cddl_string, mode, **kwargs)

    def test_too_large_tag_cli(self):
        cddl_path = self.tempd / "test.cddl"
        for tag in (2**32, 2**64 - 1):
            with self.subTest(tag=tag):
                cddl_path.write_text(f"test = [#6.{tag}(uint)]", encoding="utf-8")
                stdout, stderr = self.popen_test(
                    ["zcbor", "code", "-c", cddl_path, "-d", "-e", "-t", "test"]
                    + ["--output-cmake", self.tempd / "x.cmake"],
                    exp_retcode=1,
                )
                self.assertIn(
                    f"CDDL parsing error:\nTag {tag} in t{tag}uint is too large for generated "
                    "code: zcbor only supports tags up to 4294967295 (UINT32_MAX).\n",
                    stdout.decode("utf-8").replace("\r\n", "\n"),
                )
                self.assertNotIn("Traceback", stderr.decode("utf-8"))

    def test_invalid_tag(self):
        for cddl_class, kwargs in PARSER_CLASSES:
            with self.subTest(cddl_class=cddl_class.__name__):
                with self.assertRaisesRegex(
                    zcbor.CddlParsingError,
                    r"^Tag 18446744073709551616 is outside the range of CBOR integers "
                    r"\(-2\^64 to 2\^64-1\)\.$",
                ):
                    cddl_class.from_cddl(cddl_string="test = #6.18446744073709551616(uint)", **kwargs)

    def test_data_translator_max_tag(self):
        test = zcbor.DataTranslator.from_cddl(
            cddl_string="test = #6.18446744073709551615(uint)", default_max_qty=16
        ).my_types["test"]
        self.assertTrue(test.validate_obj(cbor2.CBORTag(2**64 - 1, 3)))
        self.assertTrue(test.validate_str(cbor2.dumps(cbor2.CBORTag(2**64 - 1, 3))))
        with self.assertRaises(zcbor.CddlValidationError):
            test.validate_obj(cbor2.CBORTag(2**64 - 2, 3))


class TestIntegerLimits(PopenTest, TempdTest):
    """CBOR integers are -2^64 to 2^64-1. Generated code supports integers down to INT64_MIN, and
    int (not uint) values up to INT64_MAX."""

    @staticmethod
    def int_cddls(val):
        """CDDL strings where val is an integer value (not a bound)."""
        return (
            f"test = {val}",
            f"test = [{val}]",
            f"test = int .eq {val}",
            f"test = [? a: int .default {val}]",
            f"test = {{{val} => uint}}",
            f"test = [{val} // tstr]",
            f"test = {val}..{val}",
        )

    def test_data_translator_cbor_limits(self):
        test = zcbor.DataTranslator.from_cddl(
            cddl_string="test = [-0x10000000000000000, 0xffffffffffffffff, int .eq -0x10000000000000000,"
            + " int .ge -0x10000000000000000, ? int .default -0x10000000000000000]",
            default_max_qty=16,
        ).my_types["test"]
        obj = [-(2**64), 2**64 - 1, -(2**64), -(2**64)]
        self.assertTrue(test.validate_obj(obj))
        self.assertTrue(test.validate_str(cbor2.dumps(obj)))
        for inv in ([-(2**64) + 1] + obj[1:], obj[:1] + [2**64 - 2] + obj[2:]):
            with self.assertRaises(zcbor.CddlValidationError):
                test.validate_obj(inv)

    def test_too_small_for_code(self):
        for val in (-(2**63) - 1, -(2**64)):
            for cddl_string in self.int_cddls(val):
                for _, kwargs in PARSER_CLASSES[2:]:
                    with self.subTest(cddl=cddl_string, **kwargs):
                        with self.assertRaisesRegex(
                            zcbor.CddlParsingError,
                            rf"^Integer {val} in \w+ is too small for generated code: zcbor only "
                            r"supports integers down to -9223372036854775808 \(INT64_MIN\)\.$",
                        ):
                            render_code(cddl_string, **kwargs)

    def test_too_large_for_code(self):
        for val in (2**63, 2**64 - 1):
            for cddl_string in (
                f"test = int .eq {val}",
                f"test = [int .eq {val}]",
                f"test = [? a: int .default {val}]",
                f"test = {{int .eq {val} => uint}}",
                f"test = [int .eq {val} // tstr]",
            ):
                for cddl_class, kwargs in PARSER_CLASSES:
                    with self.subTest(cddl=cddl_string, cddl_class=cddl_class.__name__, **kwargs):
                        if cddl_class is not zcbor.CodeGenerator:
                            cddl_class.from_cddl(cddl_string=cddl_string, **kwargs)  # No error
                            continue
                        with self.assertRaisesRegex(
                            zcbor.CddlParsingError,
                            rf"^Integer {val} in \w+ is too large for generated code: zcbor only "
                            r"supports int values up to 9223372036854775807 \(INT64_MAX\)\.$",
                        ):
                            render_code(cddl_string, **kwargs)

    def test_code_limits(self):
        """Integers that fit generated code, with valid C literals."""
        for cddl_string, exp in (
            ("test = -0x8000000000000000", "INT64_MIN"),
            ("test = int .eq -0x8000000000000000", "INT64_MIN"),
            ("test = int .eq 0x7fffffffffffffff", "INT64_MAX"),
            ("test = {int .eq 0x7fffffffffffffff => uint}", "INT64_MAX"),
            ("test = 0xffffffffffffffff", "UINT64_MAX"),
            ("test = uint .eq 0xffffffffffffffff", "UINT64_MAX"),
            ("test = 0xfffffffffffffffe", "18446744073709551614ULL"),
            ("test = 0x8000000000000000", "9223372036854775808ULL"),
            ("test = {0x8000000000000000 => uint}", "9223372036854775808ULL"),
            ("test = int .ge -0x10000000000000000", None),  # Bounds are not restricted.
            ("test = nint .gt -0x10000000000000000", None),
        ):
            for _, kwargs in PARSER_CLASSES[2:]:
                with self.subTest(cddl=cddl_string, **kwargs):
                    test = zcbor.CodeGenerator.from_cddl(cddl_string=cddl_string, **kwargs)
                    test = test.my_types["test"]
                    code = test.full_xcode(res_var=test.full_result_var())
                    if exp is not None:
                        self.assertIn(f"(state, ({exp}))", code)
                    self.assertNotIn("0000000000ULL", code)

    @staticmethod
    def range_cddls(cddl):
        """CDDL strings where cddl is an integer range."""
        return (
            f"test = {cddl}",
            f"test = [{cddl}]",
            f"test = [? a: {cddl}]",
            f"test = {{{cddl} => uint}}",
            f"test = [{cddl} // tstr]",
        )

    # Ranges that match CBOR values, but no values of the C type.
    # (range, a matching CBOR value, C type, bounds in the error message)
    ranges_outside_code = (
        ("int .ge 0x8000000000000000", 2**63, "int64_t", ">= 9223372036854775808"),
        ("int .gt 0x7fffffffffffffff", 2**64 - 1, "int64_t", "> 9223372036854775807"),
        ("int .le -0x8000000000000001", -(2**63) - 1, "int64_t", "<= -9223372036854775809"),
        ("nint .lt -0x8000000000000000", -(2**64), "int64_t", "< -9223372036854775808"),
        (
            "-0x10000000000000000..-0x8000000000000001",
            -(2**64),
            "int64_t",
            ">= -18446744073709551616 and <= -9223372036854775809",
        ),
        (
            "int .gt 0x7fffffffffffffff .lt 0xffffffffffffffff",
            2**63,
            "int64_t",
            "> 9223372036854775807 and < 18446744073709551615",
        ),
    )

    # Ranges that match no CBOR values, so no values of the C type either.
    empty_ranges = (
        "uint .lt 0",
        "uint .gt 0xffffffffffffffff",
        "uint .size 1 .gt 255",
        "nint .gt -1",
        "int .ge 10 .le 5",
        "int .gt 4 .lt 5",
        "int .ge 0x8000000000000000 .lt 0x8000000000000000",
    )

    def test_range_outside_code(self):
        for cddl, _, c_type, bounds in self.ranges_outside_code:
            for cddl_string in self.range_cddls(cddl):
                for _, kwargs in PARSER_CLASSES[2:]:
                    with self.subTest(cddl=cddl_string, **kwargs):
                        with self.assertRaisesRegex(
                            zcbor.CddlParsingError,
                            rf"^Integer range in \w+ can't be represented in generated code: "
                            rf"no {c_type} value is {escape(bounds)}\.$",
                        ):
                            render_code(cddl_string, **kwargs)

    def test_empty_range(self):
        """An empty range is no error, but a warning, and matches nothing."""
        for cddl in self.empty_ranges:
            for cddl_string in self.range_cddls(cddl):
                for _, kwargs in PARSER_CLASSES[2:]:
                    with self.subTest(cddl=cddl_string, **kwargs):
                        with self.assertWarnsRegex(
                            zcbor.CddlWarning, r"can't match any value \(the range is empty\)\.$"
                        ):
                            render_code(cddl_string, **kwargs)

    def test_data_translator_ranges_outside_code(self):
        """DataTranslator supports all CBOR integers."""
        for cddl, val, _, _ in self.ranges_outside_code:
            with self.subTest(cddl=cddl):
                test = zcbor.DataTranslator.from_cddl(
                    cddl_string=f"test = [{cddl}]", default_max_qty=16
                ).my_types["test"]
                self.assertTrue(test.validate_obj([val]))
                self.assertTrue(test.validate_str(cbor2.dumps([val])))
                with self.assertRaises(zcbor.CddlValidationError):
                    test.validate_obj([0 if val > 0 else -1])

    def test_range_partly_outside_code(self):
        """Bounds outside the C type are not checked, since the checks would always pass."""
        for cddl, exp_checks in (
            ("int .ge -0x10000000000000000", []),
            ("int .le 0xffffffffffffffff", []),
            ("int .ge -0x8000000000000001 .le 5", ["x <= 5LL"]),
            ("-0x10000000000000000..-5", ["x <= -5LL"]),
            ("-5..0xffffffffffffffff", ["x >= -5LL"]),
            ("nint .gt -0x10000000000000000", ["x <= -1LL"]),
        ):
            for _, kwargs in PARSER_CLASSES[2:]:
                with self.subTest(cddl=cddl, **kwargs):
                    test = zcbor.CodeGenerator.from_cddl(cddl_string=f"test = {cddl}", **kwargs)
                    checks = "".join(test.my_types["test"].range_checks("x"))
                    for check in exp_checks:
                        self.assertIn(f"({check})", checks)
                    self.assertEqual(len(exp_checks), checks.count("(x "))

    def test_cli(self):
        cddl_path = self.tempd / "test.cddl"
        for elem, exp_err in (
            (
                -(2**63) - 1,
                f"Integer {-(2**63) - 1} in nint{2**63 + 1} is too small for generated code: "
                "zcbor only supports integers down to -9223372036854775808 (INT64_MIN).",
            ),
            (
                f"int .eq {2**63}",
                f"Integer {2**63} in int is too large for generated code: "
                "zcbor only supports int values up to 9223372036854775807 (INT64_MAX).",
            ),
            (
                f"int .ge {2**63}",
                "Integer range in int can't be represented in generated code: "
                f"no int64_t value is >= {2**63}.",
            ),
        ):
            with self.subTest(elem=elem):
                cddl_path.write_text(f"test = [{elem}]", encoding="utf-8")
                stdout, stderr = self.popen_test(
                    ["zcbor", "code", "-c", cddl_path, "-d", "-e", "-t", "test"]
                    + ["--output-cmake", self.tempd / "x.cmake"],
                    exp_retcode=1,
                )
                self.assertIn(
                    f"CDDL parsing error:\n{exp_err}\n",
                    stdout.decode("utf-8").replace("\r\n", "\n"),
                )
                self.assertNotIn("Traceback", stderr.decode("utf-8"))

    def test_unused_types(self):
        """Types that code isn't generated for don't need to fit generated code."""
        cddl_path = self.tempd / "test.cddl"
        for foo in (
            f"#6.{2**32}(uint)",
            -(2**63) - 1,
            f"int .eq {2**63}",
            f"int .ge {2**63}",
        ):
            cddl_string = f"test = [uint]\nfoo = {foo}\nbar = [foo]"
            for mode in ("decode", "encode"):
                with self.subTest(foo=foo, mode=mode):
                    render_code(cddl_string, mode)
                    for entry_type_names in (["bar"], ["test", "bar"]):
                        with self.assertRaises(zcbor.CddlParsingError):
                            render_code(cddl_string, mode, entry_type_names)
            with self.subTest(foo=foo, cli=True):
                cddl_path.write_text(cddl_string, encoding="utf-8")
                self.popen_test(
                    ["zcbor", "code", "-c", cddl_path, "-d", "-e", "-t", "test"]
                    + ["--output-cmake", self.tempd / "x.cmake"]
                )


class TestTagValidation(PopenTest):
    cddl = """
        Bar = [uint]
        Baz = tstr
        Foo = #6.48(Bar)
        Direct = #6.48([uint])
        InList = [#6.48(Bar), uint]
        InMap = {1 => #6.48(Bar)}
        TaggedUnion = #6.48(Bar / Baz)
        UnionOfTagged = [#6.48(Bar) // #6.49(Baz)]
        OptionalLast = [uint, ?#6.48(uint)]
        RepeatedLast = [uint, *Foo]
    """

    def setUp(self):
        self.my_types = zcbor.DataTranslator.from_cddl(
            cddl_string=self.cddl, default_max_qty=16
        ).my_types
        return super().setUp()

    def assert_valid(self, type_name, *objs):
        for obj in objs:
            with self.subTest(type_name=type_name, obj=obj):
                self.assertTrue(self.my_types[type_name].validate_obj(obj))

    def assert_invalid(self, type_name, *objs):
        for obj in objs:
            with self.subTest(type_name=type_name, obj=obj):
                with self.assertRaises(zcbor.CddlValidationError):
                    self.my_types[type_name].validate_obj(obj)

    def test_tag_missing(self):
        self.assert_invalid("Foo", [1])
        self.assert_invalid("Direct", [1])
        self.assert_invalid("InList", [[1], 2])
        self.assert_invalid("InMap", {1: [1]})
        self.assert_invalid("TaggedUnion", [1], "a")
        self.assert_invalid("UnionOfTagged", [[1]], ["a"])
        self.assert_invalid("OptionalLast", [1, 2])

    def test_tag_wrong(self):
        T = cbor2.CBORTag
        self.assert_invalid("Foo", T(49, [1]), T(48, T(48, [1])), T(49, T(48, [1])))
        self.assert_invalid("Direct", T(49, [1]))
        self.assert_invalid("InList", [T(49, [1]), 2])
        self.assert_invalid("InMap", {1: T(49, [1])})
        self.assert_invalid("TaggedUnion", T(49, [1]), T(49, "a"))
        self.assert_invalid("UnionOfTagged", [T(49, [1])], [T(48, "a")])

    def test_tag_correct(self):
        T = cbor2.CBORTag
        self.assert_valid("Foo", T(48, [1]))
        self.assert_valid("Direct", T(48, [1]))
        self.assert_valid("InList", [T(48, [1]), 2])
        self.assert_valid("InMap", {1: T(48, [1])})
        self.assert_valid("TaggedUnion", T(48, [1]), T(48, "a"))
        self.assert_valid("UnionOfTagged", [T(48, [1])], [T(49, "a")])
        self.assert_valid("OptionalLast", [1], [1, T(48, 2)])
        self.assert_valid("RepeatedLast", [1], [1, T(48, [2])], [1, T(48, [2]), T(48, [3])])

    def test_tag_cli(self):
        args = ["zcbor", "validate", "-c", str(p_manifest12), "--default-max-qty", "16"]
        args += ["--yaml-compatibility", "-i", "-", "--input-as"]
        untagged = p_test_vectors12[0].read_text(encoding="utf-8").replace("\n", "").strip()
        untagged_yaml, _ = self.popen_test(
            [
                "zcbor",
                "convert",
                "-c",
                str(p_manifest12),
                "--default-max-qty",
                "16",
                "-t",
                "SUIT_Envelope",
                "--yaml-compatibility",
                "-i",
                str(p_test_vectors12[0]),
                "-o",
                "-",
                "--output-as",
                "yaml",
            ]
        )
        tagged_yaml = safe_dump({"zcbor_tag": 48, "zcbor_tag_val": safe_load(untagged_yaml)})
        wrong_tag_yaml = safe_dump({"zcbor_tag": 49, "zcbor_tag_val": safe_load(untagged_yaml)})

        for type_name, valid, invalid in (
            (
                "SUIT_Envelope",
                (("cborhex", untagged), ("yaml", untagged_yaml)),
                (("cborhex", "d830" + untagged), ("yaml", tagged_yaml)),
            ),
            (
                "SUIT_Envelope_Tagged",
                (("cborhex", "d830" + untagged), ("yaml", tagged_yaml)),
                (
                    ("cborhex", untagged),
                    ("cborhex", "d831" + untagged),
                    ("yaml", untagged_yaml),
                    ("yaml", wrong_tag_yaml),
                ),
            ),
        ):
            for exp_retcode, inputs in ((0, valid), (1, invalid)):
                for input_as, data in inputs:
                    with self.subTest(type_name=type_name, input_as=input_as, data=data[:30]):
                        if isinstance(data, str):
                            data = data.encode("utf-8")
                        self.popen_test(
                            args + [input_as, "-t", type_name], data, exp_retcode=exp_retcode
                        )


class TestNestedTags(PopenTest, TempdTest):
    """Nested tags must be in order, outermost first."""

    cddl = """
        Inner = #6.7(uint)
        Alias = #6.6(Inner)
        Grp = (#6.7(uint))
        Direct = #6.6(#6.7(uint))
        Ref = #6.6(Inner)
        RefGrp = #6.6(Grp)
        InList = [Alias]
        Triple = #6.10(#6.6(#6.7(uint)))
        TripleRef = #6.10(Alias)
        Key = #6.6(#6.7(1))
        InMap = {Key => #6.6(#6.7(uint))}
        Union = #6.6(#6.7(uint)) / #6.8(#6.9(tstr))
        TaggedUnion = #6.6(#6.7(uint) / #6.8(tstr))
        Optional = [?#6.6(#6.7(uint))]
        Repeated = [*#6.6(Inner)]
        Cbor = [bstr .cbor #6.6(#6.7(uint))]
        Any = #6.6(#6.7(any))
        Anything = any
    """

    def setUp(self):
        self.my_types = zcbor.DataTranslator.from_cddl(cddl_string=self.cddl, default_max_qty=4).my_types
        return super().setUp()

    def assert_valid(self, type_name, *objs):
        for obj in objs:
            with self.subTest(type_name=type_name, obj=obj):
                self.assertTrue(self.my_types[type_name].validate_obj(obj))

    def assert_invalid(self, type_name, *objs):
        for obj in objs:
            with self.subTest(type_name=type_name, obj=obj):
                with self.assertRaises(zcbor.CddlValidationError):
                    self.my_types[type_name].validate_obj(obj)

    def test_tag_order_parsed(self):
        self.assertEqual([6, 7], self.my_types["Direct"].tags)
        self.assertEqual([10, 6, 7], self.my_types["Triple"].tags)
        self.assertEqual([6, 7], self.my_types["Key"].tags)
        self.assertEqual([6, 7], self.my_types["Any"].tags)

    def test_tag_order(self):
        T = cbor2.CBORTag
        for type_name in ("Alias", "Direct", "Ref", "RefGrp"):
            self.assert_valid(type_name, T(6, T(7, 5)))
            self.assert_invalid(type_name, T(7, T(6, 5)), T(6, 5), T(6, T(6, T(7, 5))))
        self.assert_valid("InList", [T(6, T(7, 5))])
        self.assert_invalid("InList", [T(7, T(6, 5))])
        for type_name in ("Triple", "TripleRef"):
            self.assert_valid(type_name, T(10, T(6, T(7, 5))))
            self.assert_invalid(
                type_name, T(7, T(6, T(10, 5))), T(10, T(7, T(6, 5))), T(6, T(10, T(7, 5)))
            )
        self.assert_valid("InMap", {T(6, T(7, 1)): T(6, T(7, 5))})
        self.assert_invalid("InMap", {T(7, T(6, 1)): T(6, T(7, 5))}, {T(6, T(7, 1)): T(7, T(6, 5))})
        self.assert_valid("Union", T(6, T(7, 5)), T(8, T(9, "a")))
        self.assert_invalid("Union", T(7, T(6, 5)), T(9, T(8, "a")), T(6, T(9, "a")))
        self.assert_valid("TaggedUnion", T(6, T(7, 5)), T(6, T(8, "a")))
        self.assert_invalid("TaggedUnion", T(7, T(6, 5)), T(8, T(6, "a")))
        self.assert_valid("Optional", [], [T(6, T(7, 5))])
        self.assert_invalid("Optional", [T(7, T(6, 5))])
        self.assert_valid("Repeated", [], [T(6, T(7, 5)), T(6, T(7, 6))])
        self.assert_invalid("Repeated", [T(6, T(7, 5)), T(7, T(6, 6))])
        self.assert_valid("Cbor", [bytes.fromhex("c6c705")])
        self.assert_invalid("Cbor", [bytes.fromhex("c7c605")])
        self.assert_valid("Any", T(6, T(7, 5)), T(6, T(7, T(8, "a"))))
        self.assert_invalid("Any", T(7, T(6, 5)), T(8, T(6, T(7, 5))))

    def test_tag_order_cli(self):
        """Tags are written to, and read from, YAML and JSON outermost first."""
        cddl_path = Path(self.tempd, "nested_tags.cddl")
        cddl_path.write_text(self.cddl, encoding="utf-8")

        def convert(type_name, input_as, output_as, data, exp_retcode=0):
            args = ["zcbor", "convert", "-c", str(cddl_path), "--yaml-compatibility", "-t", type_name]
            args += ["-i", "-", "--input-as", input_as, "-o", "-", "--output-as", output_as]
            return self.popen_test(args, data, exp_retcode=exp_retcode)[0]

        def tag(tag, val):
            return {"zcbor_tag": tag, "zcbor_tag_val": val}

        for type_name, cborhex, reversed_cborhex, yaml_obj in (
            ("Direct", b"c6c705", b"c7c605", tag(6, tag(7, 5))),
            ("TripleRef", b"cac6c705", b"cac7c605", tag(10, tag(6, tag(7, 5)))),
            ("Cbor", b"8143c6c705", b"8143c7c605", [{"zcbor_bstr": tag(6, tag(7, 5))}]),
        ):
            for output_as in ("yaml", "json"):
                with self.subTest(type_name=type_name, output_as=output_as):
                    out = convert(type_name, "cborhex", output_as, cborhex)
                    self.assertEqual(yaml_obj, safe_load(out))
                    out = convert(type_name, output_as, "cborhex", out)
                    self.assertEqual(cborhex, out.replace(b"\r\n", b"\n").strip())
                    reversed_out = convert("Anything", "cborhex", output_as, reversed_cborhex)
                    convert(type_name, output_as, "cborhex", reversed_out, exp_retcode=1)
            with self.subTest(type_name=type_name):
                convert(type_name, "cborhex", "yaml", reversed_cborhex, exp_retcode=1)


def cp_from_cddl(cddl):
    return zcbor.CddlParser.from_cddl(cddl_string=cddl)


class TestParsingErrors(TestCase):
    def cddl_parsing_error_test(self, invalid_cddl, valid_cddl, message_regex=None):
        """Check that invalid CDDL raises an error and check that a valid CDDL variant passes."""
        self.assertTrue(cp_from_cddl(valid_cddl))
        if message_regex is not None:
            self.assertRaisesRegex(zcbor.CddlParsingError, message_regex, cp_from_cddl, invalid_cddl)
        else:
            self.assertRaises(zcbor.CddlParsingError, cp_from_cddl, invalid_cddl)

    def test_known_value_outside_bounds(self):
        self.cddl_parsing_error_test(
            "foo = (0..10) .eq 15",
            "foo = (0..10) .eq 10",
            r"^\.eq value 15 doesn't satisfy 0\.\.10\. Maximum value: 10\.",
        )
        self.cddl_parsing_error_test(
            "foo = (0...10) .eq 10",
            "foo = (0...10) .eq 9",
            r"^\.eq value 10 doesn't satisfy 0\.\.\.10\. Maximum value: 10 \(exclusive\)\.",
        )
        self.cddl_parsing_error_test(
            "foo = (-10..-5) .eq -3",
            "foo = (-10..-5) .eq -5",
            r"^\.eq value -3 doesn't satisfy -10\.\.-5\. Maximum value: -5\.",
        )
        self.cddl_parsing_error_test(
            "foo = (uint .size 1) .eq 1000",
            "foo = (uint .size 2) .eq 1000",
            r"\.eq value 1000 doesn't satisfy \.size 1\. Maximum value: 255\.",
        )
        self.cddl_parsing_error_test(
            'foo = tstr .size (2..3) .eq "a"',
            'foo = tstr .size (1..3) .eq "a"',
            r"\.eq value a doesn't satisfy \.size \(2\.\.3\)\. Minimum length: 2\.",
        )
        self.cddl_parsing_error_test(
            'foo = tstr .size 4 .eq "abc"',
            'foo = tstr .size 3 .eq "abc"',
            r"\.eq value abc doesn't satisfy \.size 4\. Minimum length: 4\.",
        )
        self.cddl_parsing_error_test(
            'foo = tstr .size 1 .eq "\\u00e6"',
            'foo = tstr .size 2 .eq "\\u00e6"',
            r"\.eq value .* doesn't satisfy \.size 1\. Maximum length: 1\.",
        )
        self.cddl_parsing_error_test(
            "foo = float .lt 3.14 .eq 3.14",
            "foo = float .le 3.14 .eq 3.14",
            r"\.eq value 3\.14 doesn't satisfy \.lt 3\.14\. Maximum value: 3\.14 \(exclusive\)\.",
        )
        self.cddl_parsing_error_test(
            "foo = 1000 .size 1",
            "foo = 1000 .size 2",
            r"^Value 1000 doesn't satisfy \.size 1\. Maximum value: 255\.",
        )
        self.cddl_parsing_error_test(
            "foo = -129 .size 1",
            "foo = -128 .size 1",
            r"^Value -129 doesn't satisfy \.size 1\. Minimum value: -128\.",
        )
        self.cddl_parsing_error_test(
            "foo = 5 .le 3",
            "foo = 5 .le 5",
            r"^Value 5 doesn't satisfy \.le 3\. Maximum value: 3\.",
        )
        self.cddl_parsing_error_test(
            "foo = 1 .gt 1",
            "foo = 1 .ge 1",
            r"^Value 1 doesn't satisfy \.gt 1\. Minimum value: 1 \(exclusive\)\.",
        )
        self.cddl_parsing_error_test(
            'foo = "abc" .size 4',
            'foo = "abc" .size 3',
            r"^Value abc doesn't satisfy \.size 4\. Minimum length: 4\.",
        )
        self.cddl_parsing_error_test(
            'foo = "\\u00e6" .size 1',
            'foo = "\\u00e6" .size 2',
            r"^Value .* doesn't satisfy \.size 1\. Maximum length: 1\.",
        )
        self.cddl_parsing_error_test(
            "foo = 3.14 .lt 3.14",
            "foo = 3.14 .le 3.14",
            r"^Value 3\.14 doesn't satisfy \.lt 3\.14\. Maximum value: 3\.14 \(exclusive\)\.",
        )

    def test_invalid_op(self):
        self.cddl_parsing_error_test(
            "foo = int .bar 1234", "foo = int .lt 1234", r"Invalid control operator: '\.bar'"
        )

    def test_invalid_eq(self):
        self.cddl_parsing_error_test("foo = 1 .eq 2", "foo = int .eq 2", r".*Attempting to set value.*")
        self.cddl_parsing_error_test(
            f"foo = int .eq uint",
            f"foo = int .eq 1000000",
            r".eq value must be unambiguous\.",
        )
        self.cddl_parsing_error_test(
            "foo = float .eq 2",
            "foo = float .eq 2.0",
            r"Type of \.eq value does not match type of element\. \(FLOAT != UINT\)",
        )
        self.cddl_parsing_error_test(
            "foo = uint .eq -1",
            "foo = nint .eq -1",
            r"Type of \.eq value does not match type of element\. \(UINT != NINT\)",
        )
        self.cddl_parsing_error_test(
            "foo = nint .eq 0",
            "foo = int .eq 0",
            r"Type of \.eq value does not match type of element\. \(NINT != UINT\)",
        )

    def test_invalid_default(self):
        self.cddl_parsing_error_test(
            'foo = ?int .default "hello"',
            'foo = ?tstr .default "hello"',
            r"Type of \.default value does not match type of element",
        )
        self.cddl_parsing_error_test(
            f"foo = ?int .default uint",
            f"foo = ?int .default 1000000",
            r".default must be unambiguous\.",
        )
        self.cddl_parsing_error_test(
            'foo = tstr .default "hello"',
            'foo = ?tstr .default "hello"',
            r"zcbor currently supports \.default only with the \? quantifier",
        )
        self.cddl_parsing_error_test(
            "foo = ?tstr .default bar bar = baz baz = bar",
            'foo = ?tstr .default "hello"',
            r"Circular reference detected when unpacking .default",
        )
        self.cddl_parsing_error_test(
            "foo = ?tstr .default bar bar = baz baz = bar",
            'foo = ?tstr .default "hello"',
            r"Circular reference detected when unpacking .default",
        )

    def test_invalid_map_key(self):
        self.cddl_parsing_error_test("foo = {int}", "foo = {1 => int}", r"Missing map key")
        self.cddl_parsing_error_test(
            "bar = (int) foo = {bar}", "bar = (1 => int) foo = {bar}", r"Missing map key"
        )

    def test_invalid_size(self):
        self.cddl_parsing_error_test(
            f"foo = int .size uint",
            f"foo = int .size 1",
            r".size operator must have a literal value or range\.",
        )
        self.cddl_parsing_error_test(
            f"foo = int .size -2",
            f"foo = int .size 2",
            r".size must be one of \('UINT',\), got NINT\.",
        )
        self.cddl_parsing_error_test(
            "foo = float .size 2.0",
            "foo = float .size 2",
            r".size must be one of \('UINT',\), got FLOAT\.",
        )
        self.cddl_parsing_error_test(
            f"foo = bool .size 1", f"foo = int .size 1", r"\.size cannot be applied to BOOL"
        )
        self.cddl_parsing_error_test(
            f"foo = [] .size 1", f"foo = int .size 1", r"\.size cannot be applied to LIST"
        )

    def test_invalid_size_range(self):
        self.cddl_parsing_error_test(
            "foo = tstr .size -1 .. 2",
            "foo = tstr .size 1 .. 2",
            r"Size range must be non-negative and min <= max \(got: min -1, max 2\)",
        )
        self.cddl_parsing_error_test(
            f"foo = tstr .size 1 .. uint",
            f"foo = tstr .size 1 .. 2",
            r"Range value must be unambiguous\.",
        )
        self.cddl_parsing_error_test(
            f"foo = tstr .size 1..2..",
            f"foo = tstr .size 1..2",
            r"Must have exactly one range specifier '..'/'...': 1..2..",
        )
        self.cddl_parsing_error_test(
            f"foo = tstr .size 1....2",
            f"foo = tstr .size 1...2",
            r"Must have exactly one range specifier '..'/'...': 1....2",
        )
        self.cddl_parsing_error_test(
            "foo = tstr .size 1.0 .. 2.0",
            "foo = tstr .size 1 .. 2",
            r"^\.size range must be integers, got FLOAT\.",
        )
        self.cddl_parsing_error_test(
            "foo = ?bstr .size 0..10 .default '' .cborseq *int",
            "foo = ?bstr .size 0..10 .default ''",
            r"zcbor does not support \.default and \.cbor\(seq\) together",
        )
        self.cddl_parsing_error_test(
            "foo = ?bstr .size 0..10 .default '' .cbor *int",
            "foo = ?bstr .size 0..10 .default ''",
            r"zcbor does not support \.default and \.cbor\(seq\) together",
        )

    def test_default_restrictions(self):
        """The .default value must satisfy the element's restrictions, also ones after .default."""
        bounds = r"\.default value {} doesn't satisfy the element's bounds\. "
        min_val, max_val = bounds + r"Minimum value: {}\.", bounds + r"Maximum value: {}\."
        min_len, max_len = bounds + r"Minimum length: {}\.", bounds + r"Maximum length: {}\."
        excl = r" \(exclusive\)"
        mismatch = r"\.default value {} does not match the element's value \({}\)\."
        bits_msg = r"\.default value 8 has bits outside the element's \.bits mask \(0b101\)\."
        float_size = r"\.default value {} doesn't fit in the element's largest float size \({}\)\."
        big = "1" + "0" * 40 + ".0"
        # type, restriction, invalid default, valid defaults, expected error message
        cases = (
            ("nint", ".ge -100", "-40000", ("-100", "-1"), min_val.format(-40000, -100)),
            ("int", ".gt 49", "49", ("50",), min_val.format(49, "49" + excl)),
            ("uint", ".le 3", "4", ("0", "3"), max_val.format(4, 3)),
            ("int", ".lt -5", "-5", ("-6",), max_val.format(-5, "-5" + excl)),
            ("float", ".ge 1.0", "0.5", ("1.0", "100000.0"), min_val.format(r"0\.5", r"1\.0")),
            ("float", ".lt 1.5", "1.5", ("1.25",), max_val.format(r"1\.5", r"1\.5" + excl)),
            ("(1..10)", "", "11", ("1", "10"), max_val.format(11, 10)),
            ("(1...10)", "", "10", ("9",), max_val.format(10, "10" + excl)),
            ("(-10..-1)", "", "-11", ("-10",), min_val.format(-11, -10)),
            ("uint", ".size 1", "300", ("255",), max_val.format(300, 255)),
            ("int", ".size 1", "-129", ("-128", "127"), min_val.format(-129, -128)),
            ("tstr", ".size 2", '"abc"', ('"ab"',), max_len.format("'abc'", 2)),
            ("tstr", ".size 2..3", '"a"', ('"ab"', '"abc"'), min_len.format("'a'", 2)),
            ("bstr", ".size 1..2", "'abc'", ("'a'", "'ab'"), max_len.format("'abc'", 2)),
            ("bstr", ".size 1..2", "''", ("'a'",), min_len.format("''", 1)),
            ("uint", ".eq 5", "6", ("5",), mismatch.format(6, 5)),
            ("tstr", '.eq "hi"', '"ho"', ('"hi"',), mismatch.format("'ho'", "'hi'")),
            ("tstr", '.eq "\\u00e6"', '"ae"', ('"æ"', '"\\u00e6"'), mismatch.format("'ae'", "'æ'")),
            ("bool", ".eq true", "false", ("true",), mismatch.format(False, True)),
            ("5", "", "6", ("5",), mismatch.format(6, 5)),
            ("uint", ".bits bar", "8", ("0", "5"), bits_msg),
            ("float16", "", "100000.0", ("65504.0",), float_size.format(r"100000\.0", "float16")),
            ("float16", "", "-100000.0", ("-65504.0",), float_size.format(r"-100000\.0", "float16")),
            ("float", ".size 4", big, ("100000.0",), float_size.format(r"1e\+40", "float32")),
        )
        bits_group = "\nbar = &(a: 0, b: 2)"
        parsers = (
            ("CddlParser", cp_from_cddl),
            ("DataTranslator", lambda cddl: zcbor.DataTranslator.from_cddl(cddl_string=cddl)),
            *(
                (
                    f"CodeGenerator ({mode})",
                    lambda cddl, mode=mode: zcbor.CodeGenerator.from_cddl(
                        cddl_string=cddl, mode=mode, entry_type_names=["foo"], default_bit_size=32
                    ),
                )
                for mode in ("decode", "encode")
            ),
        )
        for type_str, restriction, invalid, valid, message in cases:
            for name, from_cddl in parsers:
                for template in ("foo = ? {t} {r} .default {d}", "foo = ? {t} .default {d} {r}"):

                    def cddl(default):
                        return template.format(t=type_str, r=restriction, d=default) + bits_group

                    with self.subTest(cddl=cddl(invalid), parser=name):
                        self.assertRaisesRegex(zcbor.CddlParsingError, message, from_cddl, cddl(invalid))
                    for default in valid:
                        with self.subTest(cddl=cddl(default), parser=name):
                            from_cddl(cddl(default))

        # An invalid control group is reported, instead of checking the default against its mask.
        self.assertRaisesRegex(
            zcbor.CddlParsingError,
            r"^a and b in control group baz both have bit number 0\.$",
            cp_from_cddl,
            "foo = ? uint .bits baz .default 1\nbaz = &(a: 0, b: 0)",
        )

    def test_invalid_inequality(self):
        outside = {".lt": 1, ".gt": 1, ".ge": 2, ".le": 0}
        inside = {".lt": 2, ".gt": 0, ".ge": 1, ".le": 1}
        for ctrl_op in (".lt", ".gt", ".ge", ".le"):
            self.cddl_parsing_error_test(
                f"foo = bool {ctrl_op} 1",
                f"foo = int {ctrl_op} 1",
                r"Inequality value must be applied to a number, got BOOL",
            )
            self.cddl_parsing_error_test(
                f"foo = [] {ctrl_op} 1",
                f"foo = int {ctrl_op} 1",
                r"Inequality value must be applied to a number, got LIST",
            )
            self.cddl_parsing_error_test(
                f"foo = 1 {ctrl_op} {outside[ctrl_op]}",
                f"foo = 1 {ctrl_op} {inside[ctrl_op]}",
                rf"Value 1 doesn't satisfy \{ctrl_op} {outside[ctrl_op]}\.",
            )
            self.cddl_parsing_error_test(
                f"foo = int {ctrl_op} 2.0",
                f"foo = int {ctrl_op} 2",
                r"Inequality value for integer must be UINT or NINT, got FLOAT\.",
            )
            self.cddl_parsing_error_test(
                f"foo = uint {ctrl_op} 2.0",
                f"foo = uint {ctrl_op} 2",
                r"Inequality value for integer must be same type \(UINT\), got FLOAT\.",
            )
            self.cddl_parsing_error_test(
                f"foo = float {ctrl_op} true",
                f"foo = float {ctrl_op} 1.0",
                r"Inequality value must be one of \('FLOAT', 'UINT', 'NINT'\), got BOOL\.",
            )
            self.cddl_parsing_error_test(
                f"foo = int {ctrl_op} uint",
                f"foo = int {ctrl_op} 1",
                r"Inequality value must be unambiguous\.",
            )
            self.cddl_parsing_error_test(
                f"foo = int {ctrl_op} 1 {ctrl_op} 2",
                f"foo = int {ctrl_op} 1",
                rf"Element already has {ctrl_op}\.",
            )
            self.cddl_parsing_error_test(
                f"""
                foo = int {ctrl_op} bar
                bar = +#6.123(3)
                """,
                f"""
                foo = int {ctrl_op} bar
                bar = 3
                """,
                r"Inequality value cannot have: (tag, quantifier|quantifier, tag)",
            )
            self.cddl_parsing_error_test(
                f"foo = int {ctrl_op} 3..4",
                f"foo = int {ctrl_op} 3",
                r"Inequality value cannot have: range.",
            )

    def test_invalid_num_range(self):
        """Check that invalid CDDL with a range of numbers raises an error."""
        self.cddl_parsing_error_test(
            "foo = int .gt 3 .size 9",
            "foo = int .gt 3 .size 4",
            "Integers must have size from 0 to 8, not 9.",
        )
        self.cddl_parsing_error_test(
            "foo = 0..1..",
            "foo = 0..1",
            r"Must have exactly one range specifier '\.\.'/'\.\.\.': 0..1..",
        )
        self.cddl_parsing_error_test(
            "foo = -1.0..2", "foo = -1.0..2.0", r"Range values must both be int or both float."
        )
        self.cddl_parsing_error_test(
            "foo = 1..2.0", "foo = 1..2", r"Range values must both be int or both float."
        )


class OtherTests(TestCase):
    def test_unions1(self):
        parsed = cp_from_cddl("NestedUnion = (1 // (2 // 3))").my_types["NestedUnion"]
        self.assertEqual(2, len(parsed.value))

    def test_unions2(self):
        parsed = cp_from_cddl("""NestedUnion2 = [#6.12345(bstr) // #6.23456("foo//bar")]""")
        parsed = parsed.my_types["NestedUnion2"]
        self.assertEqual(2, len(parsed.value[0].value))

    def test_ctrl_ops1(self):
        parsed = cp_from_cddl("foo = ?bstr .cbor [int, tstr] .size 0..50")
        parsed = parsed.my_types["foo"]
        self.assertEqual("BSTR", parsed.type)
        self.assertEqual(0, parsed.min_qty)
        self.assertEqual(1, parsed.max_qty)
        self.assertEqual(0, parsed.min_size)
        self.assertEqual(50, parsed.max_size)
        self.assertEqual("LIST", parsed.cbor.type)
        self.assertEqual(2, len(parsed.cbor.value))

    def test_known_value_with_size_and_bounds(self):
        """.size and bounds only check a known value, so the type is the same as without."""
        attrs = ("type", "value", "min_value", "max_value", "size", "min_size", "max_size")
        for cddl, plain in (
            ("uint .size 1 .eq 5", "uint .eq 5"),
            ("(uint .size 1) .eq 5", "uint .eq 5"),
            ("uint .ge 5 .le 5 .eq 5", "uint .eq 5"),
            ("int .size 1 .eq -5", "int .eq -5"),
            ("nint .size 1 .gt -6 .eq -5", "nint .eq -5"),
            ('tstr .size (1..3) .eq "abc"', 'tstr .eq "abc"'),
            ('tstr .size 2 .eq "\\u00e6"', 'tstr .eq "\\u00e6"'),
            ("5 .size 1", "5"),
            ("-5 .size 1", "-5"),
            ("(5..5) .size 1", "5"),
            ("5 .size 1 .ge 3 .lt 6", "5"),
            ('"abc" .size 3', '"abc"'),
            ('"\\u00e6" .size 2', '"\\u00e6"'),
            ("'abc' .size 3", "'abc'"),
            ("5 .ge 3", "5"),
            ("-5 .gt -6 .le -5", "-5"),
            ("3.14 .le 4.0", "3.14"),
            ("3.14 .size 4 .gt 3.0", "3.14 .size 4"),
        ):
            parsed = cp_from_cddl(f"foo = {cddl}").my_types["foo"]
            exp = cp_from_cddl(f"foo = {plain}").my_types["foo"]
            self.assertEqual([getattr(exp, a) for a in attrs], [getattr(parsed, a) for a in attrs], cddl)
            self.assertEqual(exp.modifiers.keys(), parsed.modifiers.keys(), cddl)

    def test_known_value_with_size_as_value(self):
        """A known value with .size can be used where a plain value is needed."""
        for cddl in (
            "foo = uint .eq bar\nbar = 5 .size 1",
            "bar = 5 .size 1\nfoo = uint .eq bar",
            "foo = uint .eq (5 .size 1)",
        ):
            self.assertEqual(5, cp_from_cddl(cddl).my_types["foo"].value, cddl)
        for cddl in (
            "foo = [? a: (5 .size 1 / 6) .default 5]",
            "foo = [? a: (bar / 6) .default 5]\nbar = 5 .ge 1",
        ):
            union = cp_from_cddl(cddl).my_types["foo"].value[0]
            self.assertIs(union.value[0], union.default, cddl)

    def test_known_value_with_size_code(self):
        """A known value with .size generates the same code as without."""

        def render(cddl):
            code = []
            for mode in ("decode", "encode"):
                res = zcbor.CodeGenerator.from_cddl(
                    cddl_string=cddl, mode=mode, entry_type_names=["test"]
                )
                renderer = zcbor.CodeRenderer(entry_types={mode: [res.my_types["test"]]}, modes=[mode])
                code += [renderer.render_c_file("x.h", mode), renderer.render_type_file("X", [mode])]
            return code

        for cddl, plain in (
            ("[uint .size 1 .eq 5]", "[uint .eq 5]"),
            ("[5 .size 1]", "[5]"),
            ("[? a: (5 .size 1 / 6) .default 5]", "[? a: (5 / 6) .default 5]"),
            ('[tstr .size 3 .eq "abc"]', '[tstr .eq "abc"]'),
        ):
            self.assertEqual(render(f"test = {plain}"), render(f"test = {cddl}"), cddl)

    def test_ctrl_ops2(self):
        parsed = cp_from_cddl("foo = uint .size 4 .gt 3 .le 1000000").my_types["foo"]
        parsed = parsed.my_types["foo"]
        self.assertEqual("UINT", parsed.type)
        self.assertEqual(4, parsed.size)
        self.assertEqual(3, parsed.min_value)
        self.assertFalse(parsed.min_value_inclusive)
        self.assertEqual(1000000, parsed.max_value)

    def test_default1(self):
        parsed = cp_from_cddl("foo = ?int .default 42").my_types["foo"]
        self.assertEqual("INT", parsed.type)
        self.assertEqual(42, parsed.default.value)

    def test_default2(self):
        parsed = cp_from_cddl("foo = ?bool .default false").my_types["foo"]
        self.assertEqual("BOOL", parsed.type)
        self.assertEqual(False, parsed.default.value)

    def test_default3(self):
        parsed = cp_from_cddl("foo = ?([1, 2, 3] / [*tstr]) .default [1, 2, 3]").my_types["foo"]
        self.assertEqual("UNION", parsed.type)
        self.assertEqual("LIST", parsed.value[0].type)
        self.assertEqual("LIST", parsed.default.type)
        self.assertEqual(3, len(parsed.default.value))
        self.assertEqual("UINT", parsed.default.value[2].type)
        self.assertEqual(3, parsed.default.value[2].value)

    def test_default4(self):
        # Test that these don't raise an error
        cp_from_cddl("foo = ?(false / 0) .default false").my_types["foo"]
        cp_from_cddl("foo = ?(false / 0) .default 0").my_types["foo"]

    def test_default_escaped_string(self):
        """A string .default matches the union choice with the same characters, also when they
        are written with different escape sequences."""
        for cls in (zcbor.CddlParser, zcbor.DataTranslator):
            for cddl in (
                'foo = ?("b" / "A") .default "\\u0041"',
                'foo = ?("b" / "\u00e6") .default "\\u{e6}"',
                "foo = ?('b' / '\\n') .default '\\u000a'",
            ):
                with self.subTest(cls=cls.__name__, cddl=cddl):
                    parsed = cls.from_cddl(cddl_string=cddl).my_types["foo"]
                    self.assertIs(parsed.value[1], parsed.default)

    def test_nested_map_tstr_keys1(self):
        cddl = """foo = {"map1": {"map2": uint, "map3": uint}}"""
        parsed = cp_from_cddl(cddl).my_types["foo"]
        self.assertEqual("MAP", parsed.type)
        self.assertEqual(1, len(parsed.value))
        self.assertEqual("MAP", parsed.value[0].type)
        self.assertEqual(2, len(parsed.value[0].value))
        self.assertEqual("map1", parsed.value[0].key.value)
        self.assertEqual("UINT", parsed.value[0].value[0].type)
        self.assertEqual("map2", parsed.value[0].value[0].key.value)
        self.assertEqual("UINT", parsed.value[0].value[1].type)
        self.assertEqual("map3", parsed.value[0].value[1].key.value)

    def test_nested_map_tstr_keys2(self):
        cddl = r"""foo = {"\"map1\"": {"\"map2\"": uint,}}"""
        parsed = cp_from_cddl(cddl).my_types["foo"]
        self.assertEqual("MAP", parsed.type)
        self.assertEqual(1, len(parsed.value))
        self.assertEqual("MAP", parsed.value[0].type)
        self.assertEqual(1, len(parsed.value[0].value))
        self.assertEqual('\\"map1\\"', parsed.value[0].key.value)
        self.assertEqual(6, parsed.value[0].key.size)
        self.assertEqual("UINT", parsed.value[0].value[0].type)
        self.assertEqual('\\"map2\\"', parsed.value[0].value[0].key.value)
        self.assertEqual(6, parsed.value[0].value[0].key.size)

    def test_list_labels_matching_type_names(self):
        """In a list, "foo:" is a label, even when foo is a type. Also in the prelude."""
        cddl = """
            m = uint
            e10 = uint
            foo = [m, e10: int, (m: int // e10: tstr)]
            bar = {m: int}
            """
        parsed = cp_from_cddl(cddl)
        for name in ("decfrac", "bigfloat", "foo"):
            for child in parsed.my_types[name].value:
                for member in child.value if child.type == "UNION" else [child]:
                    self.assertIsNone(member.key)
        foo = parsed.my_types["foo"]
        self.assertEqual("e10", foo.value[1].label)
        self.assertEqual(["m", "e10"], [member.label for member in foo.value[2].value])
        bar = parsed.my_types["bar"]
        self.assertEqual("OTHER", bar.value[0].key.type)
        self.assertEqual("m", bar.value[0].key.value)


class TestYamlCompatKeys(PopenTest, TempdTest):
    def test_yaml_compat_keys(self):
        """Test that map, nested list, and tagged keys survive a round trip through JSON/YAML with
        --yaml-compatibility."""
        cddl_path = Path(self.tempd, "any_map.cddl")
        cddl_path.write_text("M = {* any => any}\nI = {* int => int}\n", encoding="utf-8")
        args = ["zcbor", "convert", "-c", str(cddl_path), "-i", "-", "-o", "-", "--yaml-compatibility"]
        for cbor_hex in (
            b"a1a002",  # {{}: 2}
            b"a1a1010202",  # {{1: 2}: 2}
            b"a1a181010202",  # {{[1]: 2}: 2}
            b"a181810102",  # {[[1]]: 2}
            b"a1d903e8810102",  # {1000([1]): 2}
        ):
            for fmt in ("json", "yaml"):
                with self.subTest(cbor_hex=cbor_hex, fmt=fmt):
                    out, _ = self.popen_test(
                        args + ["-t", "M", "--input-as", "cborhex", "--output-as", fmt], cbor_hex
                    )
                    out2, _ = self.popen_test(
                        args + ["-t", "M", "--input-as", fmt, "--output-as", "cborhex"], out
                    )
                    self.assertEqual(cbor_hex, out2.strip())
            with self.subTest(cbor_hex=cbor_hex, canonical=True):
                out, _ = self.popen_test(
                    args
                    + ["-t", "M", "--input-as", "cborhex", "--output-as", "cborhex"]
                    + ["--output-canonical"],
                    cbor_hex,
                )
                self.assertEqual(cbor_hex, out.strip())


class TestInvalidInputData(PopenTest, TempdTest):
    invalid = b"Invalid input data: "
    nonconforming = b"Data does not conform to the CDDL: "

    def assert_input_error(self, args, data, exp_msg):
        """Check that the command fails with exp_msg on stderr, and prints nothing to stdout."""
        stdout, stderr = self.popen_test(args, data, exp_retcode=1)
        self.assertEqual(b"", stdout)
        self.assertTrue(stderr.startswith(exp_msg), stderr)
        self.assertNotIn(b"Traceback", stderr)
        self.assertNotIn(b"Data did not decode correctly", stderr)
        return stderr

    def test_invalid_input_data(self):
        """Test that invalid input data gives a short error message instead of a traceback."""
        invalid, nonconforming = self.invalid, self.nonconforming
        wrong_type = nonconforming + b"TSTR: Wrong type"
        cddl_path = Path(self.tempd, "list.cddl")
        cddl_path.write_text("T = [uint, tstr]", encoding="utf-8")
        for cmd in ("validate", "convert"):
            args = ["zcbor", cmd, "-c", str(cddl_path), "-t", "T", "-i", "-", "--input-as"]
            if cmd == "convert":
                args = args[:-1] + ["-o", "-", "--output-as", "json", "--input-as"]
            self.popen_test(args + ["cbor"], bytes.fromhex("82016161"))
            for input_as, data, exp_msg in (
                ("cbor", bytes.fromhex("8201"), invalid),  # Truncated
                ("cbor", bytes.fromhex("820102"), wrong_type),
                ("cborhex", b"zz", invalid),
                ("yaml", b"[1, ", invalid),
                ("yaml", b"\xff\xfe", invalid),
                ("yaml", b"[1, 2]", wrong_type),
                ("json", b"[1, ", invalid),
                ("json", b"[1, 2]", wrong_type),
            ):
                with self.subTest(cmd=cmd, input_as=input_as, data=data):
                    self.assert_input_error(args + [input_as], data, exp_msg)

    def test_invalid_yaml_compat_data(self):
        """Test that malformed zcbor_* maps give a short error message instead of a traceback."""
        cddl_path = Path(self.tempd, "types.cddl")
        cddl_path.write_text(
            "M = {* int => int}\nT = #6.1000(int)\nF16 = float16\nF32 = float32\nF64 = float64\n",
            encoding="utf-8",
        )
        for cmd in ("validate", "convert"):
            args = ["zcbor", cmd, "-c", str(cddl_path), "-i", "-", "--input-as", "json"]
            args += ["--yaml-compatibility"]
            if cmd == "convert":
                args += ["-o", "-", "--output-as", "json"]
            for typ, data in (
                ("M", b'{"zcbor_keyval0": {"key": 1, "val": 2}}'),
                ("T", b'{"zcbor_tag": 1000, "zcbor_tag_val": 1}'),
                ("F16", b'{"zcbor_float16": 1.5}'),
                ("F32", b'{"zcbor_float32": 1.5}'),
                ("F64", b'{"zcbor_float64": 1.5}'),
            ):
                self.popen_test(args + ["-t", typ], data)
            keyval = b"zcbor_keyval0 must be a map with 'key' and 'val', not "
            tag = b"zcbor_tag must be an integer from 0 to 2**64-1, not "
            # After the value, the float messages contain Python's own error text.
            for typ, data, exp_msg in (
                ("M", b'{"zcbor_keyval0": {"key": 1}}', keyval + b"{'key': 1}"),
                ("M", b'{"zcbor_keyval0": null}', keyval + b"None"),
                ("T", b'{"zcbor_tag": "x", "zcbor_tag_val": 1}', tag + b"'x'"),
                ("T", b'{"zcbor_tag": -1, "zcbor_tag_val": 1}', tag + b"-1"),
                ("T", b'{"zcbor_tag": true, "zcbor_tag_val": 1}', tag + b"True"),
                ("T", b'{"zcbor_tag": false, "zcbor_tag_val": 1}', tag + b"False"),
                ("F16", b'{"zcbor_float16": "x"}', b"Invalid Float16 value 'x': "),
                ("F16", b'{"zcbor_float16": null}', b"Invalid Float16 value None: "),
                ("F16", b'{"zcbor_float16": 1e10}', b"Invalid Float16 value 10000000000.0: "),
                ("F32", b'{"zcbor_float32": 1e300}', b"Invalid Float32 value 1e+300: "),
                ("F64", b'{"zcbor_float64": null}', b"Invalid Float64 value None: "),
                ("F16", b'{"zcbor_float16": true}', b"Invalid Float16 value True: not a number"),
                ("F64", b'{"zcbor_float64": false}', b"Invalid Float64 value False: not a number"),
            ):
                with self.subTest(cmd=cmd, data=data):
                    self.assert_input_error(args + ["-t", typ], data, self.invalid + exp_msg)

    def test_union_errors(self):
        """Test that a failed union lists the error of each member, also when nested."""
        cddl_path = Path(self.tempd, "union.cddl")
        cddl_path.write_text('T = uint / tstr\nM = {"a" => uint / tstr}\n', encoding="utf-8")
        for cmd in ("validate", "convert"):
            args = ["zcbor", cmd, "-c", str(cddl_path), "-i", "-", "--input-as", "json"]
            if cmd == "convert":
                args += ["-o", "-", "--output-as", "json"]
            for typ, data in (("T", b"[]"), ("M", b'{"a": []}')):
                with self.subTest(cmd=cmd, typ=typ):
                    stderr = self.assert_input_error(
                        args + ["-t", typ], data, self.nonconforming + b"No matches for union"
                    )
                    self.assertIn(b"\n  UINT: Wrong type", stderr)
                    self.assertIn(b"\n  TSTR: Wrong type", stderr)
                    self.assertNotIn(b"Errors:", stderr)

    def test_invalid_cbor_bstr(self):
        """Test that a bstr whose contents don't match its .cbor type gives a CDDL error, while
        malformed outer data still gives an invalid input error."""
        cddl_path = Path(self.tempd, "cbor_bstr.cddl")
        cddl_path.write_text("T = [bstr .cbor uint]\nR = [* bstr .cbor uint]\n", encoding="utf-8")
        for cmd in ("validate", "convert"):
            args = ["zcbor", cmd, "-c", str(cddl_path), "-i", "-"]
            if cmd == "convert":
                args += ["-o", "-", "--output-as", "cborhex"]
            hex_args = args + ["--input-as", "cborhex"]
            json_args = args + ["--input-as", "json", "--yaml-compatibility"]
            for typ, data in (("T", b"814101"), ("R", b"8241014102")):
                self.popen_test(hex_args + ["-t", typ], data)
            self.popen_test(json_args + ["-t", "R"], b'[{"zcbor_bstr": "01"}]')
            for in_args, typ, data, exp_msg in (
                (hex_args, "T", b"814118", self.nonconforming + b"Invalid CBOR in .cbor bstr: "),
                (hex_args, "T", b"8140", self.nonconforming),  # Empty bstr
                (hex_args, "T", b"814160", self.nonconforming),  # tstr in bstr
                (hex_args, "R", b"8241014118", self.nonconforming),
                (hex_args, "T", b"8141", self.invalid),  # Truncated outer data
                (json_args, "R", b'[{"zcbor_bstr": "01"}, {"zcbor_bstr": "18"}]', self.nonconforming),
                (json_args, "R", b'[{"zcbor_bstr": "zz"}]', self.invalid),
            ):
                with self.subTest(cmd=cmd, typ=typ, data=data):
                    self.assert_input_error(in_args + ["-t", typ], data, exp_msg)

    def test_yaml_compat_key_errors(self):
        """Test that unsupported zcbor_keyval keys give a short error message."""
        cddl_path = Path(self.tempd, "any_map.cddl")
        cddl_path.write_text("M = {* any => any}\nI = {* int => int}\n", encoding="utf-8")
        args = ["zcbor", "convert", "-c", str(cddl_path), "-i", "-", "-o", "-", "--yaml-compatibility"]
        for typ, input_as, data, exp_msg in (
            ("I", "json", b'{"zcbor_keyval0": {"key": {}, "val": 2}}', self.nonconforming),
            ("I", "json", b'{"zcbor_keyval0": {"key": [[1]], "val": 2}}', self.nonconforming),
            ("M", "yaml", b"{zcbor_keyval0: {key: !!set {1: null}, val: 2}}", self.invalid),
        ):
            with self.subTest(data=data):
                self.assert_input_error(
                    args + ["-t", typ, "--input-as", input_as, "--output-as", "json"], data, exp_msg
                )

    def test_union_errors_api(self):
        """Test that decode_obj() prints nothing, and doesn't keep errors from earlier calls."""
        cddl = zcbor.DataTranslator.from_cddl(cddl_string="T = uint / tstr", default_max_qty=16)
        translator = cddl.my_types["T"]
        messages = []
        for _ in range(2):
            with redirect_stdout(StringIO()) as stdout:
                with self.assertRaises(zcbor.CddlValidationError) as e:
                    translator.decode_obj([], True)
            self.assertEqual("", stdout.getvalue())
            messages.append(str(e.exception))
        self.assertIn("UINT: Wrong type", messages[0])
        self.assertLessEqual(len(messages[1]), len(messages[0]))


if __name__ == "__main__":
    main()
