/*
 * Copyright (c) 2020 Nordic Semiconductor ASA
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <zephyr/ztest.h>
#include <math.h>
#include <corner_cases.h>
#include <zcbor_decode.h>
#include <common_test.h>
#include <zcbor_print.h>

static void zassert_zcbor_string(struct zcbor_string *str, uint8_t *expected, size_t len)
{
	zassert_equal(len, str->len, "exp: %s\n", expected);
	zassert_mem_equal(expected, str->value, len, "exp: %s\n", expected);
}


ZTEST(cbor_decode_test5, test_numbers)
{
	size_t decode_len = 0xFFFFFFFF;
	const uint8_t payload_numbers1[] = {
		LIST(A),
			0x01, // 1
			0x21, // -2
			0x05, // 5
			0x19, 0x01, 0x00, // 256
			0x1A, 0x01, 0x02, 0x03, 0x04, // 0x01020304
			0x39, 0x13, 0x87, // -5000
			0x1A, 0xEE, 0x6B, 0x28, 0x00, // 4000000000
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -2^31
			0x00, // 0
			0xD9, 0xFF, 0xFF, 0x01, // 1 tagged (0xFFFF)
		END
	};
	int ret;

	struct Numbers numbers;
	ret = cbor_decode_Numbers(payload_numbers1, sizeof(payload_numbers1) - 1, &numbers, &decode_len);
	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, ret, "%d\r\n", ret); // Payload too small.
	zassert_equal(0xFFFFFFFF, decode_len, NULL); // Should be untouched
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Numbers(payload_numbers1,
		sizeof(payload_numbers1) + 1, &numbers, &decode_len), NULL); // Payload too large
	zassert_equal(sizeof(payload_numbers1), decode_len, NULL);

	zassert_equal(5, numbers.fourtoten, NULL);
	zassert_equal(256, numbers.twobytes, NULL);
	zassert_equal(0x01020304, numbers.onetofourbytes, NULL);
	zassert_equal(-5000, numbers.minusfivektoplustwohundred, "%d", numbers.minusfivektoplustwohundred);
	zassert_equal(-2147483648, numbers.negint, NULL);
	zassert_equal(0, numbers.posint, NULL);
	zassert_equal(1, numbers.tagged_int, NULL);
}


ZTEST(cbor_decode_test5, test_numbers2)
{
	size_t decode_len = 0xFFFFFFFF;
	const uint8_t payload_numbers2[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x80000000
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x00, // 0
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_1[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x3B, 0x01, 2, 3, 4, 5, 6, 7, 8, // -0x0102030405060709
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, // 0xFFFFFFFFFFFFFFFF
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv2[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x3A, 0x80, 0x00, 0x00, 0x01, // -0x8000_0002 INV
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv3[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000 INV
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv4[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456 INV
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv5[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001 INV
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv6[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x3B, 0x01, 2, 3, 4, 5, 6, 7, 8, // -0x0102030405060709
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x20, // -1 INV
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv7[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x7F, 0xFF, 0xFF, 0xFF, // 0x7FFFFFFF
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x00, // 0
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD3, 0x03, // #6.1235(3) INV
		END
	};
	const uint8_t payload_numbers2_inv8[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x80000001 INV
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x00, // 0
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	const uint8_t payload_numbers2_inv9[] = {
		LIST(8),
			0x1A, 0x00, 0x12, 0x34, 0x56, // 0x123456
			0x1A, 0x80, 0x00, 0x00, 0x00, // 0x80000000 INV
			0x1B, 0x01, 2, 3, 4, 5, 6, 7, 8, // 0x0102030405060708
			0x1B, 0x11, 2, 3, 4, 5, 6, 7, 9, // 0x1102030405060709
			0x00, // 0
			0x3A, 0x80, 0x00, 0x00, 0x00, // -0x8000_0001
			0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -0x8000_0000
			0xD9, 0x04, 0xD2, 0x03, // #6.1234(3)
		END
	};
	struct Numbers2 numbers2;
	int ret;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Numbers2(payload_numbers2,
		sizeof(payload_numbers2), &numbers2, &decode_len), NULL);

	zassert_equal(0x123456, numbers2.threebytes, NULL);
	zassert_equal(-0x80000000L, numbers2.int32, NULL);
	zassert_equal(0x0102030405060708, numbers2.big_int, NULL);
	zassert_equal(0x1102030405060709, numbers2.big_uint, NULL);
	zassert_equal(0, numbers2.big_uint2, NULL);
	zassert_equal(3, numbers2.tagged_int, NULL);

	ret = cbor_decode_Numbers2(payload_numbers2_1,
		sizeof(payload_numbers2_1), &numbers2, &decode_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\r\n", ret);

	zassert_equal(0x123456, numbers2.threebytes, NULL);
	zassert_equal(0x7FFFFFFFL, numbers2.int32, NULL);
	zassert_equal(-0x0102030405060709, numbers2.big_int, NULL);
	zassert_equal(0x1102030405060709, numbers2.big_uint, NULL);
	zassert_equal(0xFFFFFFFFFFFFFFFF, numbers2.big_uint2, NULL);
	zassert_equal(3, numbers2.tagged_int, NULL);

	ret = cbor_decode_Numbers2(payload_numbers2_inv2,
		sizeof(payload_numbers2_inv2), &numbers2, &decode_len);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Numbers2(payload_numbers2_inv3,
		sizeof(payload_numbers2_inv3), &numbers2, &decode_len), NULL);

	ret = cbor_decode_Numbers2(payload_numbers2_inv4,
		sizeof(payload_numbers2_inv4), &numbers2, &decode_len);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Numbers2(payload_numbers2_inv5,
		sizeof(payload_numbers2_inv5), &numbers2, &decode_len), NULL);

	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_Numbers2(payload_numbers2_inv6,
		sizeof(payload_numbers2_inv6), &numbers2, &decode_len), NULL);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Numbers2(payload_numbers2_inv7,
		sizeof(payload_numbers2_inv7), &numbers2, &decode_len), NULL);

	ret = cbor_decode_Numbers2(payload_numbers2_inv8,
		sizeof(payload_numbers2_inv8), &numbers2, &decode_len);
	zassert_equal(sizeof(numbers2.int32) == 4 ? ZCBOR_ERR_INT_SIZE : ZCBOR_ERR_WRONG_RANGE,
		ret, "%d\r\n", ret);

	zassert_equal(sizeof(numbers2.int32) == 4 ? ZCBOR_ERR_INT_SIZE : ZCBOR_ERR_WRONG_RANGE,
		cbor_decode_Numbers2(payload_numbers2_inv9,
		sizeof(payload_numbers2_inv9), &numbers2, &decode_len), NULL);
}


/** Test that when unions contain tagged elements (with #6.x), without
 *  indirection, the tags are enforced correctly.
*/
ZTEST(cbor_decode_test5, test_tagged_union)
{
	size_t decode_len;
	const uint8_t payload_tagged_union1[] = {0xD9, 0x10, 0xE1, 0xF5};
	const uint8_t payload_tagged_union2[] = {0xD9, 0x09, 0x29, 0x10};
	const uint8_t payload_tagged_union3_inv[] = {0xD9, 0x10, 0xE1, 0x10};

	struct TaggedUnion result;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_TaggedUnion(payload_tagged_union1,
		sizeof(payload_tagged_union1), &result, &decode_len));

	zassert_equal(sizeof(payload_tagged_union1), decode_len, NULL);
	zassert_equal(TaggedUnion_t4321bool_c, result.TaggedUnion_choice, NULL);
	zassert_true(result.t4321bool, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_TaggedUnion(payload_tagged_union2,
		sizeof(payload_tagged_union2), &result, &decode_len), NULL);

	zassert_equal(TaggedUnion_t2345uint_c, result.TaggedUnion_choice, NULL);
	zassert_equal(0x10, result.t2345uint, NULL);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_TaggedUnion(payload_tagged_union3_inv,
		sizeof(payload_tagged_union3_inv), &result, &decode_len), NULL);
}


/** Test that nested tags are decoded in order, outermost first, and that swapping any two
 *  nested tags makes the decoding fail.
 */
ZTEST(cbor_decode_test5, test_nested_tags)
{
	const uint8_t payload_nested_tags1[] = {LIST(8),
		0xC6, 0xC7, 0x01, /* nt_direct: #6.6(#6.7(1)) */
		0xC6, 0xC7, 0x02, /* nt_ref: #6.6(#6.7(2)) */
		0xC6, 0xC7, 0x03, /* nt_alias: #6.6(#6.7(3)) */
		0xCA, 0xC6, 0xC7, 0x04, /* nt_triple: #6.10(#6.6(#6.7(4))) */
		0xC6, 0xC7, 0x05, /* nt_union: #6.6(#6.7(5)) */
		0x43, 0xC6, 0xC7, 0x06, /* nt_cbor: << #6.6(#6.7(6)) >> */
		0xC6, 0xC7, 0x07, /* nt_opt: #6.6(#6.7(7)) */
		MAP(1), 0xC6, 0xC7, 0x01, 0xC6, 0xC7, 0x08, END /* nt_map: {#6.6(#6.7(1)): #6.6(#6.7(8))} */
		END
	};
	const uint8_t payload_nested_tags2[] = {LIST(7),
		0xC6, 0xC7, 0x01, /* nt_direct: #6.6(#6.7(1)) */
		0xC6, 0xC7, 0x02, /* nt_ref: #6.6(#6.7(2)) */
		0xC6, 0xC7, 0x03, /* nt_alias: #6.6(#6.7(3)) */
		0xCA, 0xC6, 0xC7, 0x04, /* nt_triple: #6.10(#6.6(#6.7(4))) */
		0xC8, 0xC9, 0x61, 0x61, /* nt_union: #6.8(#6.9("a")) */
		0x43, 0xC6, 0xC7, 0x06, /* nt_cbor: << #6.6(#6.7(6)) >> */
		MAP(1), 0xC6, 0xC7, 0x01, 0xC6, 0xC7, 0x08, END /* nt_map: {#6.6(#6.7(1)): #6.6(#6.7(8))} */
		END
	};
	/* Offsets of the first of two nested tags to swap, and the resulting error. */
	const struct {
		const uint8_t *payload;
		size_t len;
		size_t offset;
		int err;
	} swaps[] = {
		{payload_nested_tags1, sizeof(payload_nested_tags1), 1, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 4, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 7, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 10, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 11, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 14, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 18, ZCBOR_ERR_WRONG_VALUE},
		/* nt_opt is absent, so nt_map is decoded from it. */
		{payload_nested_tags1, sizeof(payload_nested_tags1), 21, ZCBOR_ERR_WRONG_TYPE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 25, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags1, sizeof(payload_nested_tags1), 28, ZCBOR_ERR_WRONG_VALUE},
		{payload_nested_tags2, sizeof(payload_nested_tags2), 14, ZCBOR_ERR_WRONG_VALUE},
	};
	uint8_t payload_inv[sizeof(payload_nested_tags1)];
	struct NestedTags result;
	size_t decode_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedTags(payload_nested_tags1,
		sizeof(payload_nested_tags1), &result, &decode_len), NULL);
	zassert_equal(sizeof(payload_nested_tags1), decode_len, NULL);
	zassert_equal(1, result.nt_direct, NULL);
	zassert_equal(2, result.nt_ref, NULL);
	zassert_equal(3, result.nt_alias, NULL);
	zassert_equal(4, result.nt_triple, NULL);
	zassert_equal(NestedTags_nt_union_nt_union_uint_c, result.nt_union_choice, NULL);
	zassert_equal(5, result.nt_union_uint, NULL);
	zassert_equal(6, result.nt_cbor_cbor, NULL);
	zassert_true(result.nt_opt_present, NULL);
	zassert_equal(7, result.nt_opt, NULL);
	zassert_equal(8, result.NestedTagsKey, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedTags(payload_nested_tags2,
		sizeof(payload_nested_tags2), &result, &decode_len), NULL);
	zassert_equal(sizeof(payload_nested_tags2), decode_len, NULL);
	zassert_equal(NestedTags_nt_union_nt_union_tstr_c, result.nt_union_choice, NULL);
	zassert_zcbor_string(&result.nt_union_tstr, "a", 1);
	zassert_false(result.nt_opt_present, NULL);

	for (size_t i = 0; i < ARRAY_SIZE(swaps); i++) {
		memcpy(payload_inv, swaps[i].payload, swaps[i].len);
		payload_inv[swaps[i].offset] = swaps[i].payload[swaps[i].offset + 1];
		payload_inv[swaps[i].offset + 1] = swaps[i].payload[swaps[i].offset];

		int err = cbor_decode_NestedTags(payload_inv, swaps[i].len, &result, &decode_len);

		zassert_equal(swaps[i].err, err, "swap %zu: %d\r\n", i, err);
	}
}

ZTEST(cbor_decode_test5, test_number_map)
{
	size_t decode_len = 0xFFFFFFFF;
	const uint8_t payload_number_map1[] = {
		MAP(3),
			0x64, 'b', 'y', 't', 'e',
			0x18, 42,
			0x69, 'o', 'p', 't', '_', 's', 'h', 'o', 'r', 't',
			0x19, 0x12, 0x34,
			0x68, 'o', 'p', 't', '_', 'c', 'b', 'o', 'r',
			0x45, 0x1A, 0x12, 0x34, 0x56, 0x78,
		END
	};
	const uint8_t payload_number_map2[] = {
		MAP(1),
			0x64, 'b', 'y', 't', 'e',
			0x04,
		END
	};
	const uint8_t payload_number_map3[] = {
		MAP(2),
			0x64, 'b', 'y', 't', 'e',
			0x18, 42,
			0x69, 'o', 'p', 't', '_', 's', 'h', 'o', 'r', 't',
			0x12,
		END
	};
	const uint8_t payload_number_map4_inv[] = {
		MAP(2),
			0x64, 'b', 'y', 't', 'e',
			0x19, 42, 42,
		END
	};
	const uint8_t payload_number_map5_inv[] = {
		MAP(2),
			0x64, 'b', 'y', 't', 'e',
			0x18, 42,
			0x69, 'o', 'p', 't', '_', 's', 'h', 'o', 'r', 't',
			0x1A, 0x12, 0x34, 0x56, 0x78,
		END
	};
	const uint8_t payload_number_map6_inv[] = {
		MAP(2),
			0x64, 'b', 'y', 't', 'e',
			0x18, 42,
			0x68, 'o', 'p', 't', '_', 'c', 'b', 'o', 'r',
			0x43, 0x19, 0x12, 0x34,
		END
	};
	const uint8_t payload_number_map7_inv[] = {
		MAP(1),
			0x64, 'B', 'y', 't', 'e',
			0x04,
		END
	};

	struct NumberMap number_map;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NumberMap(payload_number_map1,
		sizeof(payload_number_map1), &number_map, &decode_len), NULL);
	zassert_equal(42, number_map.byte, NULL);
	zassert_true(number_map.opt_short_present, NULL);
	zassert_equal(0x1234, number_map.opt_short, NULL);
	zassert_true(number_map.opt_cbor_present, NULL);
	zassert_equal(0x12345678, number_map.opt_cbor.opt_cbor_cbor, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NumberMap(payload_number_map2,
		sizeof(payload_number_map2), &number_map, &decode_len), NULL);
	zassert_equal(4, number_map.byte, NULL);
	zassert_false(number_map.opt_short_present, NULL);
	zassert_false(number_map.opt_cbor_present, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NumberMap(payload_number_map3,
		sizeof(payload_number_map3), &number_map, &decode_len), NULL);
	zassert_equal(42, number_map.byte, NULL);
	zassert_true(number_map.opt_short_present, NULL);
	zassert_equal(0x12, number_map.opt_short, NULL);
	zassert_false(number_map.opt_cbor_present, NULL);

	zassert_equal(ZCBOR_ERR_INT_SIZE, cbor_decode_NumberMap(payload_number_map4_inv,
		sizeof(payload_number_map4_inv), &number_map, &decode_len), NULL);

	int res = cbor_decode_NumberMap(payload_number_map5_inv,
		sizeof(payload_number_map5_inv), &number_map, &decode_len);
	zassert_equal(ARR_ERR1, res, "%d\r\n", res);

	zassert_equal(ARR_ERR1, cbor_decode_NumberMap(payload_number_map6_inv,
		sizeof(payload_number_map6_inv), &number_map, &decode_len), NULL);

	res = cbor_decode_NumberMap(payload_number_map7_inv,
		sizeof(payload_number_map7_inv), &number_map, &decode_len);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%d\r\n", res);
}

ZTEST(cbor_decode_test5, test_strings)
{
	const uint8_t payload_strings1[] = {
		LIST(6),
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x59, 0x01, 0x2c, // 300 bytes
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0xC0, 0x78, 0x1E, // 30 bytes
		0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
		0x58, STR_LEN(29, 1), // Numbers (len: 29)
			LIST(A),
				0x01, // 1
				0x21, // -2
				0x05, // 5
				0x19, 0xFF, 0xFF, // 0xFFFF
				0x18, 0x18, // 24
				0x00, // 0
				0x1A, 0xEE, 0x6B, 0x28, 0x00, // 4000000000
				0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -2^31
				0x1A, 0xFF, 0xFF, 0xFF, 0xFF, // 0xFFFFFFFF
				0xD9, 0xFF, 0xFF, 0x09, // 9, tagged (0xFFFF)
			END
		STR_LEN(0x52, 3), // Simples (len: 18)
			LIST(5),
				0xF5, // True
				0xF4, // False
				0xF4, // False
				0xF6, // Nil
				0xF7, // Undefined
			END
			LIST(5),
				0xF5, // True
				0xF4, // False
				0xF5, // True
				0xF6, // Nil
				0xF7, // Undefined
			END
			LIST(5),
				0xF5, // True
				0xF4, // False
				0xF4, // False
				0xF6, // Nil
				0xF7, // Undefined
			END
		0x59, 0x01, STR_LEN(0x68, 3), // Strings (len: 360)
			LIST(5),
			0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
			0x59, 0x01, 0x2c, // 300 bytes
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,0,1,2,3,4,5,6,7,8,9,
			0xC0, 0x6A, // 10 bytes
			0,1,2,3,4,5,6,7,8,9,
			0x58, STR_LEN(29, 1), // Numbers (len: 29)
				LIST(A),
					0x01, // 1
					0x21, // -2
					0x05, // 5
					0x19, 0xFF, 0xFF, // 0xFFFF
					0x18, 0x18, // 24
					0x00, // 0
					0x1A, 0xEE, 0x6B, 0x28, 0x00, // 4000000000
					0x3A, 0x7F, 0xFF, 0xFF, 0xFF, // -2^31
					0x1A, 0xFF, 0xFF, 0xFF, 0xFF, // 0xFFFFFFFF
					0xD9, 0xFF, 0xFF, 0x29, // -10, tagged (0xFFFF)
				END
			STR_LEN(0x46, 1), // Simples (len: 6)
				LIST(5),
					0xF5, // True
					0xF4, // False
					0xF4, // False
					0xF6, // Nil
					0xF7, // Undefined
				END
			END
		END
	};

	struct Strings strings1;
	struct Strings strings2;
	struct Numbers numbers1;
	struct Numbers numbers2;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Strings(payload_strings1,
		sizeof(payload_strings1), &strings1, NULL), NULL);
	zassert_true(strings1.optCborStrings_present, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Strings(strings1.optCborStrings.value,
		strings1.optCborStrings.len, &strings2, NULL), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Numbers(strings1.cborNumbers.value,
		strings1.cborNumbers.len, &numbers1, NULL), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Numbers(strings2.cborNumbers.value,
		strings2.cborNumbers.len, &numbers2, NULL), NULL);

	zassert_equal(300, strings1.threehundrebytebstr.len, NULL);
	zassert_equal(0, strings1.threehundrebytebstr.value[0], NULL);
	zassert_equal(9, strings1.threehundrebytebstr.value[299], NULL);
	zassert_equal(30, strings1.tentothirtybytetstr.len, NULL);
	zassert_equal(STR_LEN(29, 1), strings1.cborNumbers.len, NULL);
	zassert_equal(3, strings1.cborseqSimples_cbor_count, NULL);
	zassert_false(strings1.cborseqSimples_cbor[0].boolval, NULL);
	zassert_true(strings1.cborseqSimples_cbor[1].boolval, NULL);
	zassert_false(strings1.cborseqSimples_cbor[2].boolval, NULL);

	zassert_equal(300, strings2.threehundrebytebstr.len, NULL);
	zassert_equal(10, strings2.tentothirtybytetstr.len, NULL);
	zassert_equal(5, numbers2.fourtoten, NULL);
	zassert_equal(0xFFFF, numbers2.twobytes, NULL);
	zassert_equal(24, numbers2.onetofourbytes, NULL);
	zassert_equal(0, numbers2.minusfivektoplustwohundred, NULL);
	zassert_equal(-2147483648, numbers2.negint, NULL);
	zassert_equal(0xFFFFFFFF, numbers2.posint, NULL);
	zassert_equal(-10, numbers2.tagged_int, NULL);
	zassert_equal(1, strings2.cborseqSimples_cbor_count, NULL);
	zassert_false(strings2.cborseqSimples_cbor[0].boolval, NULL);
}

ZTEST(cbor_decode_test5, test_simples)
{
	uint8_t payload_simple1[] = {LIST(5), 0xF5, 0xF4, 0xF4, 0xF6, 0xF7, END};
	uint8_t payload_simple2[] = {LIST(5), 0xF5, 0xF4, 0xF5, 0xF6, 0xF7, END};
	uint8_t payload_simple_inv3[] = {LIST(5), 0xF7, 0xF4, 0xF4, 0xF6, 0xF7, END};
	uint8_t payload_simple_inv4[] = {LIST(5), 0xF5, 0xF7, 0xF4, 0xF6, 0xF7, END};
	uint8_t payload_simple_inv5[] = {LIST(5), 0xF5, 0xF4, 0xF7, 0xF6, 0xF7, END};
	uint8_t payload_simple_inv6[] = {LIST(5), 0xF5, 0xF4, 0xF5, 0xF7, 0xF7, END};
	uint8_t payload_simple_inv7[] = {LIST(5), 0xF5, 0xF4, 0xF5, 0xF6, 0xF6, END};
	uint8_t payload_simple_inv8[] = {LIST(5), 0xF5, 0xF4, 0xF5, 0xF6, 0xF5, END};
	uint8_t payload_simple_inv9[] = {LIST(5), 0xF5, 0xF4, 0xF6, 0xF6, 0xF7, END};
	uint8_t payload_simple_inv10[] = {LIST(5), 0xF5, 0xF5, 0xF5, 0xF6, 0xF7, END};
	uint8_t payload_simple_inv11[] = {LIST(5), 0xF4, 0xF4, 0xF5, 0xF6, 0xF7, END};

	struct Simples result;
	size_t len_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Simple2(payload_simple1, sizeof(payload_simple1), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Simple2(payload_simple2, sizeof(payload_simple2), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv3, sizeof(payload_simple_inv3), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv4, sizeof(payload_simple_inv4), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_Simple2(payload_simple_inv5, sizeof(payload_simple_inv5), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv6, sizeof(payload_simple_inv6), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv7, sizeof(payload_simple_inv7), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv8, sizeof(payload_simple_inv8), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_Simple2(payload_simple_inv9, sizeof(payload_simple_inv9), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv10, sizeof(payload_simple_inv10), &result, &len_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Simple2(payload_simple_inv11, sizeof(payload_simple_inv11), &result, &len_decode), NULL);
}

ZTEST(cbor_decode_test5, test_string_overflow)
{
	const uint8_t payload_overflow[] = {
		0x5A, 0xFF, 0xFF, 0xF0, 0x00, /* overflows to before this string. */
	};

	struct zcbor_string result_overflow;
	size_t out_len;

	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, cbor_decode_SingleBstr(payload_overflow, sizeof(payload_overflow), &result_overflow, &out_len), NULL);
}

ZTEST(cbor_decode_test5, test_optional)
{
	const uint8_t payload_optional1[] = {
		LIST(3), 0xCA /* tag */, 0xF4 /* False */, 0x02, 0x03,
		END
	};
	const uint8_t payload_optional2[] = {
		LIST(2), 0xCA /* tag */, 0xF4 /* False */, 0x03,
		END
	};
	const uint8_t payload_optional3_inv[] = {
		LIST(2), 0xCA /* tag */, 0xF4 /* False */, 0x02,
		END
	};
	const uint8_t payload_optional4[] = {
		LIST(3), 0xCA /* tag */, 0xF4 /* False */, 0x02, 0x01,
		END
	};
	const uint8_t payload_optional5[] = {
		LIST(3), 0xCA /* tag */, 0xF5 /* True */, 0x02, 0x02,
		END
	};
	const uint8_t payload_optional6[] = {
		LIST(4), 0xCA /* tag */, 0xF5 /* True */, 0xF4 /* False */, 0x02, 0x02,
		END
	};
	const uint8_t payload_optional7_inv[] = {
		LIST(2), 0xCB /* wrong tag */, 0xF4 /* False */, 0x03,
		END
	};
	const uint8_t payload_optional8_inv[] = {
		LIST(2), 0xF4 /* False (no tag first) */, 0x03,
		END
	};
	const uint8_t payload_optional9[] = {
		LIST(4), 0xCA /* tag */, 0xF4 /* False */, 0x02, 0x03, 0x08,
		END
	};
	const uint8_t payload_optional10[] = {
		LIST(6), 0xCA /* tag */, 0xF4 /* False */, 0x02, 0x03, 0x08, 0x08, 0x08,
		END
	};
	const uint8_t payload_optional11_inv[] = {
		LIST(6), 0xCA /* tag */, 0xF4 /* False */, 0x02, 0x03, 0x08, 0x08, 0x09,
		END
	};
	const uint8_t payload_optional12[] = {
		LIST(3), 0xCA /* tag */, 0xF4 /* False */, 0x02, 0x08,
		END
	};

	struct Optional optional;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional1,
			sizeof(payload_optional1), &optional, NULL), NULL);
	zassert_false(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(3, optional.manduint, NULL);
	zassert_equal(0, optional.multi8_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional2,
			sizeof(payload_optional2), &optional, NULL), NULL);
	zassert_false(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_false(optional.opttwo_present, NULL);
	zassert_equal(3, optional.manduint, NULL);
	zassert_equal(0, optional.multi8_count, NULL);

	int ret = cbor_decode_Optional(payload_optional3_inv,
			sizeof(payload_optional3_inv), &optional, NULL);
	zassert_equal(ARR_ERR3, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional4,
			sizeof(payload_optional4), &optional, NULL), NULL);
	zassert_false(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(1, optional.manduint, NULL);
	zassert_equal(0, optional.multi8_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional5,
			sizeof(payload_optional5), &optional, NULL), NULL);
	zassert_true(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(2, optional.manduint, NULL);
	zassert_equal(0, optional.multi8_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional6,
			sizeof(payload_optional6), &optional, NULL), NULL);
	zassert_true(optional.boolval, NULL);
	zassert_true(optional.optbool_present, NULL);
	zassert_false(optional.optbool, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(2, optional.manduint, NULL);
	zassert_equal(0, optional.multi8_count, NULL);

	ret = cbor_decode_Optional(payload_optional7_inv,
			sizeof(payload_optional7_inv), &optional, NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_Optional(payload_optional8_inv,
			sizeof(payload_optional8_inv), &optional, NULL), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional9,
			sizeof(payload_optional9), &optional, NULL), NULL);
	zassert_false(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(3, optional.manduint, NULL);
	zassert_equal(1, optional.multi8_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Optional(payload_optional10,
			sizeof(payload_optional10), &optional, NULL), NULL);
	zassert_false(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(3, optional.manduint, NULL);
	zassert_equal(3, optional.multi8_count, NULL);

	ret = cbor_decode_Optional(payload_optional11_inv,
			sizeof(payload_optional11_inv), &optional, NULL);
	zassert_equal(ARR_ERR1, ret, "%d\r\n", ret);

	ret = cbor_decode_Optional(payload_optional12,
			sizeof(payload_optional12), &optional, NULL);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\r\n", ret);
	zassert_false(optional.boolval, NULL);
	zassert_false(optional.optbool_present, NULL);
	zassert_true(optional.opttwo_present, NULL);
	zassert_equal(8, optional.manduint, NULL);
	zassert_equal(0, optional.multi8_count, NULL);

}

ZTEST(cbor_decode_test5, test_union)
{
	const uint8_t payload_union1[] = {0x01, 0x21};
	const uint8_t payload_union2[] = {0x03, 0x23};
	const uint8_t payload_union3[] = {0x03, 0x04};
	const uint8_t payload_union4[] = {
		0x67, 0x22, 0x68, 0x65, 0x6c, 0x6c, 0x6f, 0x22 // "hello"
	};
	const uint8_t payload_union6[] = {
		0x03, 0x23, 0x03, 0x23, 0x03, 0x23,
		0x03, 0x23, 0x03, 0x23, 0x03, 0x23
	};
	const uint8_t payload_union7_long[] = {0x03, 0x23, 0x03, 0x04};
	const uint8_t payload_union8_long[] = {0x03, 0x23, 0x03};
	const uint8_t payload_union9_long[] = {0x03, 0x04, 0x03, 0x04};
	const uint8_t payload_union10_inv[] = {
		0x03, 0x23, 0x03, 0x23, 0x03, 0x23, 0x03, 0x23,
		0x03, 0x23, 0x03, 0x23, 0x03, 0x23}; /* Too many */
	size_t decode_len;

	struct Union union_r;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union1, sizeof(payload_union1),
				&union_r, NULL), NULL);
	zassert_equal(Union_Group_m_c, union_r.Union_choice, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union2, sizeof(payload_union2),
				&union_r, NULL), NULL);
	zassert_equal(Union_MultiGroup_m_c, union_r.Union_choice, NULL);
	zassert_equal(1, union_r.MultiGroup_m.MultiGroup_count, "was %d\r\n", union_r.MultiGroup_m.MultiGroup_count);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union3, sizeof(payload_union3),
				&union_r, NULL), NULL);
	zassert_equal(Union_uint3_l_c, union_r.Union_choice, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union4, sizeof(payload_union4),
				&union_r, NULL), NULL);
	zassert_equal(Union_hello_tstr_c, union_r.Union_choice, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union6, sizeof(payload_union6),
				&union_r, &decode_len), NULL);
	zassert_equal(Union_MultiGroup_m_c, union_r.Union_choice, NULL);
	zassert_equal(6, union_r.MultiGroup_m.MultiGroup_count, NULL);
	zassert_equal(12, decode_len, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union7_long, sizeof(payload_union7_long),
				&union_r, &decode_len), NULL);
	zassert_equal(2, decode_len, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union8_long, sizeof(payload_union8_long),
				&union_r, &decode_len), NULL);
	zassert_equal(2, decode_len, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union9_long, sizeof(payload_union9_long),
				&union_r, &decode_len), NULL);
	zassert_equal(2, decode_len, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Union(payload_union10_inv, sizeof(payload_union10_inv),
				&union_r, &decode_len), NULL);
	zassert_equal(6, union_r.MultiGroup_m.MultiGroup_count, NULL);
	zassert_equal(12, decode_len, NULL);
}

ZTEST(cbor_decode_test5, test_levels)
{
	const uint8_t payload_levels1[] = {
		LIST(1), // Level1
		LIST(2), // Level2
		LIST(4), // Level3 no 1
		LIST(1), 0x00, END // Level4 no 1
		LIST(1), 0x00, END // Level4 no 2
		LIST(1), 0x00, END // Level4 no 3
		LIST(1), 0x00, END // Level4 no 4
		END
		LIST(4), // Level3 no 2
		LIST(1), 0x00, END // Level4 no 1
		LIST(1), 0x00, END // Level4 no 2
		LIST(1), 0x00, END // Level4 no 3
		LIST(1), 0x00, END // Level4 no 4
		END END END
	};

	struct Level2 level1;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Level1(payload_levels1,
		sizeof(payload_levels1), &level1, NULL), NULL);

	zassert_equal(2, level1.Level3_m_count, NULL);
	zassert_equal(4, level1.Level3_m[0].Level4_m_count, NULL);
	zassert_equal(4, level1.Level3_m[1].Level4_m_count, NULL);
}


ZTEST(cbor_decode_test5, test_map)
{
	const uint8_t payload_map1[] = {
		MAP(4), LIST(2), 0x05, 0x06, END 0xF4, // [5,6] => false
		0x07, 0x01, // 7 => 1
		0xf6, 0x45, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // nil => "hello"
		0xf6, 0x40, // nil => ""
		END
	};
	const uint8_t payload_map2_inv[] = {
		MAP(4), LIST(2), 0x05, 0x06, END 0xF4, // [5,6] => false
		0x07, 0x01, // 7 => 1
		0xf6, 0x45, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // nil => "hello"
		END
	};
	const uint8_t payload_map3[] = {
		MAP(5), LIST(2), 0x05, 0x06, END 0xF5, // [5,6] => true
		0x07, 0x01, // 7 => 1
		0xf6, 0x45, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // nil => "hello"
		0xf6, 0x40, // nil => ""
		0xf6, 0x40, // nil => ""
		END
	};

	/* Wrong list length. Will not fail for indefinite length arrays. */
	const uint8_t payload_map4_inv[] = {
		MAP(6), LIST(2), 0x05, 0x06, END 0xF4, // [5,6] => false
		0x07, 0x01, // 7 => 1
		0xf6, 0x45, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // nil => "hello"
		0xf6, 0x40, // nil => ""
		0xf6, 0x40, // nil => ""
		END
	};
	const uint8_t payload_map5[] = {
		MAP(4), LIST(2), 0x05, 0x06, END 0xF4, // [5,6] => false
		0x27, 0x01, // -8 => 1
		0xf6, 0x45, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // nil => "hello"
		0xf6, 0x40, // nil => ""
		END
	};

	struct Map map;

	zassert_equal(union_nint8uint_c, -8,
		"The union_int optimization seems to not be working.\r\n");

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Map(payload_map1, sizeof(payload_map1),
			&map, NULL), NULL);
	zassert_false(map.listkey, NULL);
	zassert_equal(union_uint7uint_c, map.Union_choice, NULL);
	zassert_equal(1, map.uint7uint, NULL);
	zassert_equal(2, map.twotothree_count, NULL);
	zassert_equal(5, map.twotothree[0].len, NULL);
	zassert_mem_equal("hello", map.twotothree[0].value, 5, NULL);
	zassert_equal(0, map.twotothree[1].len, NULL);

	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_Map(payload_map2_inv, sizeof(payload_map2_inv),
			&map, NULL), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Map(payload_map3, sizeof(payload_map3),
			&map, NULL), NULL);
	zassert_true(map.listkey, NULL);
	zassert_equal(union_uint7uint_c, map.Union_choice, NULL);
	zassert_equal(1, map.uint7uint, NULL);
	zassert_equal(3, map.twotothree_count, NULL);
	zassert_equal(5, map.twotothree[0].len, NULL);
	zassert_mem_equal("hello", map.twotothree[0].value, 5, NULL);
	zassert_equal(0, map.twotothree[1].len, NULL);
	zassert_equal(0, map.twotothree[2].len, NULL);

#ifdef TEST_INDEFINITE_LENGTH_ARRAYS
	zassert_equal(ZCBOR_SUCCESS,
#else
	zassert_equal(ARR_ERR1,
#endif
		cbor_decode_Map(payload_map4_inv, sizeof(payload_map4_inv),
			&map, NULL), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Map(payload_map5, sizeof(payload_map5),
			&map, NULL), NULL);
	zassert_false(map.listkey, NULL);
	zassert_equal(union_nint8uint_c, map.Union_choice, NULL);
	zassert_equal(1, map.nint8uint, NULL);
	zassert_equal(2, map.twotothree_count, NULL);
}


static bool my_decode_EmptyMap(zcbor_state_t *state, void *unused)
{
	size_t payload_len_out;
	int res = cbor_decode_EmptyMap(state->payload,
		state->payload_end - state->payload, NULL, &payload_len_out);

	if (!res) {
		state->payload += payload_len_out;
	}
	return !res;
}


ZTEST(cbor_decode_test5, test_empty_map)
{
	const uint8_t payload1[] = {MAP(0), END};
	const uint8_t payload2_inv[] = {MAP(1), END};
	const uint8_t payload3_inv[] = {MAP(1), 0, END};
	const uint8_t payload4[] = {MAP(0), END MAP(0), END MAP(0), END};
	size_t num_decode;

	ZCBOR_STATE_D(state, 0, payload4, sizeof(payload4), 3, 0);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_EmptyMap(payload1, sizeof(payload1), NULL, NULL), NULL);
#ifdef TEST_INDEFINITE_LENGTH_ARRAYS
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_EmptyMap(payload2_inv, sizeof(payload2_inv), NULL, NULL), NULL);
#else
	zassert_equal(ARR_ERR1, cbor_decode_EmptyMap(payload2_inv, sizeof(payload2_inv), NULL, NULL), NULL);
#endif
	zassert_equal(ARR_ERR1, cbor_decode_EmptyMap(payload3_inv, sizeof(payload3_inv), NULL, NULL), NULL);
	zassert_true(zcbor_multi_decode(3, 3, &num_decode, my_decode_EmptyMap, state, NULL, 0), NULL);
	zassert_equal(3, num_decode, NULL);
}


ZTEST(cbor_decode_test5, test_nested_list_map)
{
	const uint8_t payload_nested_lm1[] = {LIST(0), END};
	const uint8_t payload_nested_lm2[] = {LIST(1), MAP(0), END END};
	const uint8_t payload_nested_lm3[] = {LIST(1), MAP(1), 0x01, 0x04, END END};
	const uint8_t payload_nested_lm4_inv[] = {LIST(1), MAP(2), 0x01, 0x04, 0x1, 0x4, END END};
	const uint8_t payload_nested_lm5[] = {LIST(2), MAP(0), END MAP(1), 0x01, 0x04, END END};
	const uint8_t payload_nested_lm6_inv[] = {LIST(2), MAP(0), END MAP(1), 0x04, END END};
	const uint8_t payload_nested_lm7[] = {LIST(3), MAP(0), END MAP(0), END MAP(0), END END};
	struct NestedListMap listmap;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedListMap(payload_nested_lm1,
			sizeof(payload_nested_lm1), &listmap, NULL), NULL);
	zassert_equal(0, listmap.map_count, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedListMap(payload_nested_lm2,
			sizeof(payload_nested_lm2), &listmap, NULL), NULL);
	zassert_equal(1, listmap.map_count, NULL);
	zassert_false(listmap.map[0].uint4_present, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedListMap(payload_nested_lm3,
			sizeof(payload_nested_lm3), &listmap, NULL), NULL);
	zassert_equal(1, listmap.map_count, NULL);
	zassert_true(listmap.map[0].uint4_present, NULL);
	zassert_equal(1, listmap.map[0].uint4_present, NULL);
	zassert_equal(ARR_ERR1, cbor_decode_NestedListMap(payload_nested_lm4_inv,
			sizeof(payload_nested_lm4_inv), &listmap, NULL), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedListMap(payload_nested_lm5,
			sizeof(payload_nested_lm5), &listmap, NULL), NULL);
	zassert_equal(2, listmap.map_count, NULL);
	zassert_false(listmap.map[0].uint4_present, NULL);
	zassert_true(listmap.map[1].uint4_present, NULL);
	zassert_equal(ARR_ERR1, cbor_decode_NestedListMap(payload_nested_lm6_inv,
			sizeof(payload_nested_lm6_inv), &listmap, NULL), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedListMap(payload_nested_lm7,
			sizeof(payload_nested_lm7), &listmap, NULL), NULL);
	zassert_equal(3, listmap.map_count, NULL);
	zassert_false(listmap.map[0].uint4_present, NULL);
	zassert_false(listmap.map[1].uint4_present, NULL);
	zassert_false(listmap.map[2].uint4_present, NULL);
}

ZTEST(cbor_decode_test5, test_nested_map_list_map)
{
	const uint8_t payload_nested_mlm1[] = {MAP(1), LIST(0), END LIST(0), END END};
	const uint8_t payload_nested_mlm2[] = {MAP(1), LIST(0), END LIST(1), MAP(0), END END END};
	const uint8_t payload_nested_mlm3[] = {MAP(1), LIST(0), END LIST(2), MAP(0), END MAP(0), END END END};
	const uint8_t payload_nested_mlm4_inv[] = {MAP(1), LIST(0), END LIST(1), MAP(1), MAP(0), END END END END};
	const uint8_t payload_nested_mlm5[] = {MAP(2), LIST(0), END LIST(0), END LIST(0), END LIST(0), END END};
	const uint8_t payload_nested_mlm6[] = {MAP(3), LIST(0), END LIST(0), END LIST(0), END LIST(0), END LIST(0), END LIST(2), MAP(0), END MAP(0), END END END};
	struct NestedMapListMap maplistmap;

	int ret = cbor_decode_NestedMapListMap(payload_nested_mlm1,
			sizeof(payload_nested_mlm1), &maplistmap, NULL);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\r\n", ret);
	zassert_equal(1, maplistmap.map_l_count, NULL);
	zassert_equal(0, maplistmap.map_l[0].map_count, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedMapListMap(payload_nested_mlm2,
			sizeof(payload_nested_mlm2), &maplistmap, NULL), NULL);
	zassert_equal(1, maplistmap.map_l_count, NULL);
	zassert_equal(1, maplistmap.map_l[0].map_count, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedMapListMap(payload_nested_mlm3,
			sizeof(payload_nested_mlm3), &maplistmap, NULL), NULL);
	zassert_equal(1, maplistmap.map_l_count, NULL);
	zassert_equal(2, maplistmap.map_l[0].map_count, NULL);
	ret = cbor_decode_NestedMapListMap(payload_nested_mlm4_inv,
			sizeof(payload_nested_mlm4_inv), &maplistmap, NULL);
	zassert_equal(ZCBOR_ERR_ITERATIONS, ret, "%d\r\n", ret);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedMapListMap(payload_nested_mlm5,
			sizeof(payload_nested_mlm5), &maplistmap, NULL), NULL);
	zassert_equal(2, maplistmap.map_l_count, NULL);
	zassert_equal(0, maplistmap.map_l[0].map_count, NULL);
	zassert_equal(0, maplistmap.map_l[1].map_count, NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedMapListMap(payload_nested_mlm6,
			sizeof(payload_nested_mlm6), &maplistmap, NULL), NULL);
	zassert_equal(3, maplistmap.map_l_count, NULL);
	zassert_equal(0, maplistmap.map_l[0].map_count, NULL);
	zassert_equal(0, maplistmap.map_l[1].map_count, NULL);
	zassert_equal(2, maplistmap.map_l[2].map_count, NULL);
}


ZTEST(cbor_decode_test5, test_range)
{
	const uint8_t payload_range1[] = {LIST(3),
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x00,
		END
	};

	const uint8_t payload_range2[] = {LIST(6),
		0x05,
		0x08, 0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x00, 0x0A,
		END
	};

	const uint8_t payload_range3_inv[] = {LIST(4),
		0x06, // outside range
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x00,
		END
	};

	const uint8_t payload_range4_inv[] = {LIST(4),
		0x00,
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x0B, //outside range
		END
	};

	const uint8_t payload_range5[] = {LIST(5),
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x07,
		END
	};

	const uint8_t payload_range6_inv[] = {LIST(4),
		0x67, 0x68, 0x65, 0x6c, 0x6c, 0x6f, 0x6f, 0x6f, // "hellooo" -> too long
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x07,
		END
	};

	const uint8_t payload_range7_inv[] = {LIST(5),
		0x22,
		0x62, 0x68, 0x65, // "he" -> too short
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x07,
		END
	};

	const uint8_t payload_range8_inv[] = {LIST(5),
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x07, 0x08, 0x18, // Last too large
		END
	};

	const uint8_t payload_range9[] = {0x84,
		0x28,
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x0
	};

	const uint8_t payload_range10_inv[] = {0x84,
		0x25,
		0x08,
		0x65, 0x68, 0x65, 0x6c, 0x6c, 0x6f, // "hello"
		0x0
	};

	struct Range output;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Range(payload_range1, sizeof(payload_range1),
				&output, NULL), NULL);
	zassert_false(output.optMinus5to5_present, NULL);
	zassert_false(output.optStr3to6_present, NULL);
	zassert_false(output.optMinus9toMinus6excl_present, NULL);
	zassert_equal(1, output.multi8_count, NULL);
	zassert_equal(1, output.multiHello_count, NULL);
	zassert_equal(1, output.multi0to10_count, NULL);
	zassert_equal(0, output.multi0to10[0], NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Range(payload_range2, sizeof(payload_range2),
				&output, NULL), NULL);
	zassert_true(output.optMinus5to5_present, NULL);
	zassert_equal(5, output.optMinus5to5, "was %d", output.optMinus5to5);
	zassert_false(output.optStr3to6_present, NULL);
	zassert_false(output.optMinus9toMinus6excl_present, NULL);
	zassert_equal(2, output.multi8_count, NULL);
	zassert_equal(1, output.multiHello_count, NULL);
	zassert_equal(2, output.multi0to10_count, NULL);
	zassert_equal(0, output.multi0to10[0], NULL);
	zassert_equal(10, output.multi0to10[1], NULL);

	int ret = cbor_decode_Range(payload_range3_inv, sizeof(payload_range3_inv),
				&output, NULL);
	zassert_equal(ZCBOR_ERR_ITERATIONS, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_Range(payload_range4_inv, sizeof(payload_range4_inv),
				&output, NULL), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Range(payload_range5, sizeof(payload_range5),
				&output, NULL), NULL);
	zassert_false(output.optMinus5to5_present, NULL);
	zassert_true(output.optStr3to6_present, NULL);
	zassert_equal(5, output.optStr3to6.len, NULL);
	zassert_mem_equal("hello", output.optStr3to6.value, 5, NULL);
	zassert_false(output.optMinus9toMinus6excl_present, NULL);
	zassert_equal(1, output.multi8_count, NULL);
	zassert_equal(2, output.multiHello_count, NULL);
	zassert_equal(1, output.multi0to10_count, NULL);
	zassert_equal(7, output.multi0to10[0], NULL);

	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_Range(payload_range6_inv, sizeof(payload_range6_inv),
				&output, NULL), NULL);

	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_Range(payload_range7_inv, sizeof(payload_range7_inv),
				&output, NULL), NULL);

	ret = cbor_decode_Range(payload_range8_inv, sizeof(payload_range8_inv),
				&output, NULL);
	zassert_equal(ARR_ERR1, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Range(payload_range9, sizeof(payload_range9),
				&output, NULL), NULL);
	zassert_false(output.optMinus5to5_present, NULL);
	zassert_false(output.optStr3to6_present, NULL);
	zassert_true(output.optMinus9toMinus6excl_present, NULL);
	zassert_equal(-9, output.optMinus9toMinus6excl, NULL);
	zassert_equal(1, output.multi8_count, NULL);
	zassert_equal(1, output.multiHello_count, NULL);
	zassert_equal(1, output.multi0to10_count, NULL);
	zassert_equal(0, output.multi0to10[0], NULL);

	ret = cbor_decode_Range(payload_range10_inv, sizeof(payload_range10_inv),
				&output, NULL);
	zassert_equal(ZCBOR_ERR_ITERATIONS, ret, "%d\r\n", ret);
}


ZTEST(cbor_decode_test5, test_value_range)
{
	const uint8_t payload_value_range1[] = {LIST(8),
		11,
		0x19, 0x03, 0xe7, // 999
		0x29, // -10
		1,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range2[] = {LIST(C),
		0x18, 100, // 100
		0x39, 0x03, 0xe8, // -1001
		0x18, 100, // 100
		0,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		0x04,
		0x42, 'h', 'i', // "hi"
		0xFA, 0x40, 0x48, 0xf5, 0xc3,
		0xF5,
		END
	};

	const uint8_t payload_value_range3_inv[] = {LIST(8),
		10,
		0x19, 0x03, 0xe7, // 999
		0x29, // -10
		1,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range4_inv[] = {LIST(8),
		11,
		0x19, 0x03, 0xe8, // 1000
		0x29, // -10
		1,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range5_inv[] = {LIST(8),
		11,
		0x19, 0x03, 0xe7, // 999
		0x2a, // -11
		1,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range6_inv[] = {LIST(8),
		11,
		0x19, 0x03, 0xe7, // 999
		0x29, // -10
		2,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range7_inv[] = {LIST(8),
		11,
		0x19, 0x03, 0xe7, // 999
		0x29, // -10
		1,
		0x18, 43, // 42
		0x65, 'w', 'o', 'r', 'l', 'e', // "worle"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range8_inv[] = {LIST(8),
		11,
		0x19, 0x03, 0xe7, // 999
		0x29, // -10
		1,
		0x18, 42, // 42
		0x66, 'w', 'o', 'r', 'l', 'd', 'd', // "worldd"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range9_inv[] = {LIST(8),
		11,
		0x19, 0x03, 0xe7, // 999
		0x29, // -10
		1,
		0x18, 42, // 42
		0x64, 'w', 'o', 'r', 'l', // "worl"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range10_inv[] = {LIST(8),
		11,
		0x39, 0x03, 0xe6, // -999
		0x39, // -10
		1,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range11_inv[] = {LIST(8),
		11,
		0x1a, 0x10, 0x00, 0x00, 0x00, // 0x10000000
		0x39, 0x03, 0xe8, // -1001
		1,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		END
	};

	const uint8_t payload_value_range12_inv[] = {LIST(C),
		0x18, 100, // 100
		0x39, 0x03, 0xe8, // -1001
		0x18, 100, // 100
		0,
		0x18, 42, // 42
		0x65, 'w', 'o', 'r', 'l', 'd', // "world"
		0xFB, 0x40, 0x09, 0x1e, 0xb8, 0x51, 0xeb, 0x85, 0x1f, // 3.14
		0xF5,
		0x01, // TOO LOW
		0x42, 'h', 'i', // "hi"
		0xFA, 0x40, 0x48, 0xf5, 0xc3,
		0xF5,
		END
	};

	struct ValueRange exp_output_value_range1 = {
		.greater10 = 11,
		.less1000 = 999,
		.greatereqmin10 = -10,
		.lesseq1 = 1,
		.default3 = 3,
		.defaulthello = {
			.value = "hello",
			.len = 5,
		},
		.defaulte = 2.72,
		.defaultfalse = false,
	};
	struct ValueRange exp_output_value_range2 = {
		.greater10 = 100,
		.less1000 = -1001,
		.greatereqmin10 = 100,
		.lesseq1 = 0,
		.default3 = 4,
		.defaulthello = {
			.value = "hi",
			.len = 2,
		},
		.defaulte = 3.14,
		.defaultfalse = true,
	};

	struct ValueRange output;
	size_t out_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_ValueRange(payload_value_range1, sizeof(payload_value_range1),
					&output, &out_len), NULL);
	zassert_equal(sizeof(payload_value_range1), out_len, NULL);
	zassert_equal(exp_output_value_range1.greater10,
			output.greater10, NULL);
	zassert_equal(exp_output_value_range1.less1000,
			output.less1000, NULL);
	zassert_equal(exp_output_value_range1.greatereqmin10,
			output.greatereqmin10, NULL);
	zassert_equal(exp_output_value_range1.lesseq1,
			output.lesseq1, NULL);
	zassert_equal(exp_output_value_range1.default3,
			output.default3, NULL);
	zassert_equal(exp_output_value_range1.defaulthello.len,
			output.defaulthello.len, NULL);
	zassert_mem_equal(exp_output_value_range1.defaulthello.value,
			output.defaulthello.value, output.defaulthello.len, NULL);
	zassert_equal(exp_output_value_range1.defaulte,
			output.defaulte, NULL);
	zassert_equal(exp_output_value_range1.defaultfalse,
			output.defaultfalse, NULL);

	int ret = cbor_decode_ValueRange(payload_value_range2, sizeof(payload_value_range2),
					&output, &out_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(payload_value_range2), out_len, "%d != %d", sizeof(payload_value_range2), out_len);
	zassert_equal(exp_output_value_range2.greater10,
			output.greater10, NULL);
	zassert_equal(exp_output_value_range2.less1000,
			output.less1000, NULL);
	zassert_equal(exp_output_value_range2.greatereqmin10,
			output.greatereqmin10, NULL);
	zassert_equal(exp_output_value_range2.lesseq1,
			output.lesseq1, NULL);
	zassert_equal(exp_output_value_range2.default3,
			output.default3, NULL);
	zassert_equal(exp_output_value_range2.defaulthello.len,
			output.defaulthello.len, NULL);
	zassert_mem_equal(exp_output_value_range2.defaulthello.value,
			output.defaulthello.value, output.defaulthello.len, NULL);
	zassert_equal(exp_output_value_range2.defaulte,
			output.defaulte, NULL);
	zassert_equal(exp_output_value_range2.defaultfalse,
			output.defaultfalse, NULL);

	int res = cbor_decode_ValueRange(payload_value_range3_inv,
				sizeof(payload_value_range3_inv), &output, &out_len);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, res, "%s\n", zcbor_error_str(res));
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_ValueRange(payload_value_range4_inv,
				sizeof(payload_value_range4_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_ValueRange(payload_value_range5_inv,
				sizeof(payload_value_range5_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_ValueRange(payload_value_range6_inv,
				sizeof(payload_value_range6_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_ValueRange(payload_value_range7_inv,
				sizeof(payload_value_range7_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_ValueRange(payload_value_range8_inv,
				sizeof(payload_value_range8_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_ValueRange(payload_value_range9_inv,
				sizeof(payload_value_range9_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_ValueRange(payload_value_range10_inv,
				sizeof(payload_value_range10_inv), &output, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_ValueRange(payload_value_range11_inv,
				sizeof(payload_value_range11_inv), &output, &out_len), NULL);
	// HIGH_ELEM_COUNT because the entry is optional, so decoding continues to the end of the list.
	ret = cbor_decode_ValueRange(payload_value_range12_inv,
				sizeof(payload_value_range12_inv), &output, &out_len);
	zassert_equal(ARR_ERR1, ret, "%s != %s\n", zcbor_error_str(ARR_ERR1), zcbor_error_str(ret));
}


ZTEST(cbor_decode_test5, test_value_range2)
{
	const uint8_t payload_value_range2_1[] = {LIST(2),
		0x18, 100, // 100
		0x18, 50, // 50
		END
	};
	const uint8_t payload_value_range2_2_inv[] = {LIST(2),
		0x18, 99, // 99 - should fail
		0x18, 50, // 50
		END
	};
	const uint8_t payload_value_range2_3_inv[] = {LIST(2),
		0x18, 101, // 101 - should fail
		0x18, 50, // 50
		END
	};
	const uint8_t payload_value_range2_4_inv[] = {LIST(2),
		0x18, 100, // 100
		0x18, 49, // 49 - should fail
		END
	};
	const uint8_t payload_value_range2_5_inv[] = {LIST(2),
		0x18, 100, // 100
		0x18, 51, // 51 - should fail
		END
	};

	struct ValueRange2 output;
	size_t out_len;

	int ret = cbor_decode_ValueRange2(payload_value_range2_1, sizeof(payload_value_range2_1),
					&output, &out_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(100, output.le100ge100, NULL);
	zassert_equal(50, output.gt49lt51, NULL);

	ret = cbor_decode_ValueRange2(payload_value_range2_2_inv, sizeof(payload_value_range2_2_inv),
					&output, &out_len);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));

	ret = cbor_decode_ValueRange2(payload_value_range2_3_inv, sizeof(payload_value_range2_3_inv),
					&output, &out_len);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));

	ret = cbor_decode_ValueRange2(payload_value_range2_4_inv, sizeof(payload_value_range2_4_inv),
					&output, &out_len);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));

	ret = cbor_decode_ValueRange2(payload_value_range2_5_inv, sizeof(payload_value_range2_5_inv),
					&output, &out_len);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));
}


ZTEST(cbor_decode_test5, test_empty_range)
{
	const uint8_t payload_empty_range1[] = {LIST(3),
		0x61, 'a', // "a"
		0x61, 'b', // "b"
		0x61, 'c', // "c"
		END
	};
	const uint8_t payload_empty_range2_inv[] = {LIST(3),
		0x03, // 3 - no uint matches
		0x61, 'b', // "b"
		0x61, 'c', // "c"
		END
	};
	const uint8_t payload_empty_range3_inv[] = {LIST(3),
		0x61, 'a', // "a"
		0x05, // 5 - no uint matches
		0x61, 'c', // "c"
		END
	};
	const uint8_t payload_empty_range4_inv[] = {LIST(3),
		0x61, 'a', // "a"
		0x0A, // 10 - no uint matches
		0x61, 'c', // "c"
		END
	};
	const uint8_t payload_empty_range5_inv[] = {LIST(3),
		0x61, 'a', // "a"
		0x61, 'b', // "b"
		0x00, // 0 - no uint matches
		END
	};

	struct EmptyRange output;
	size_t out_len;

	int ret = cbor_decode_EmptyRange(payload_empty_range1, sizeof(payload_empty_range1),
					&output, &out_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(EmptyRange_a_aTstr_c, output.a_choice, NULL);
	zassert_equal(EmptyRange_b_bTstr_c, output.b_choice, NULL);
	zassert_equal(EmptyRange_c_cTstr_c, output.c_choice, NULL);

	ret = cbor_decode_EmptyRange(payload_empty_range2_inv, sizeof(payload_empty_range2_inv),
					&output, &out_len);
	zassert_not_equal(ZCBOR_SUCCESS, ret, NULL);

	ret = cbor_decode_EmptyRange(payload_empty_range3_inv, sizeof(payload_empty_range3_inv),
					&output, &out_len);
	zassert_not_equal(ZCBOR_SUCCESS, ret, NULL);

	ret = cbor_decode_EmptyRange(payload_empty_range4_inv, sizeof(payload_empty_range4_inv),
					&output, &out_len);
	zassert_not_equal(ZCBOR_SUCCESS, ret, NULL);

	ret = cbor_decode_EmptyRange(payload_empty_range5_inv, sizeof(payload_empty_range5_inv),
					&output, &out_len);
	zassert_not_equal(ZCBOR_SUCCESS, ret, NULL);
}


/* The .default values need a wider type than the bounds would give on their own. */
ZTEST(cbor_decode_test5, test_wide_default)
{
	const uint8_t payload_wide_default1[] = {LIST(1),
		MAP(0), END
		END
	};
	const uint8_t payload_wide_default2[] = {LIST(5),
		MAP(1), 0x01, 0x29, END // {1: -10}
		0x00, // 0
		0x01, // 1
		0x1B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, // INT64_MAX
		0x20, // -1
		END
	};
	const uint8_t payload_wide_default3[] = {LIST(2),
		MAP(0), END
		0x05, // 5
		END
	};

	struct WideDefault output;
	size_t out_len;

	int ret = cbor_decode_WideDefault(payload_wide_default1, sizeof(payload_wide_default1),
					&output, &out_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_false(output.uint1int_present, NULL);
	zassert_equal(2147483648LL, output.uint1int, NULL);
	zassert_false(output.wd_uint_present, NULL);
	zassert_equal(4294967296ULL, output.wd_uint, NULL);
	zassert_false(output.wd_uint64max_present, NULL);
	zassert_equal(UINT64_MAX, output.wd_uint64max, NULL);
	zassert_false(output.wd_int_present, NULL);
	zassert_equal(INT64_MIN, output.wd_int, NULL);
	zassert_false(output.wd_nint_present, NULL);
	zassert_equal(-2147483649LL, output.wd_nint, NULL);

	ret = cbor_decode_WideDefault(payload_wide_default2, sizeof(payload_wide_default2),
					&output, &out_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_true(output.uint1int_present, NULL);
	zassert_equal(-10, output.uint1int, NULL);
	zassert_true(output.wd_uint_present, NULL);
	zassert_equal(0, output.wd_uint, NULL);
	zassert_true(output.wd_uint64max_present, NULL);
	zassert_equal(1, output.wd_uint64max, NULL);
	zassert_true(output.wd_int_present, NULL);
	zassert_equal(INT64_MAX, output.wd_int, NULL);
	zassert_true(output.wd_nint_present, NULL);
	zassert_equal(-1, output.wd_nint, NULL);

	ret = cbor_decode_WideDefault(payload_wide_default3, sizeof(payload_wide_default3),
					&output, &out_len);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_false(output.uint1int_present, NULL);
	zassert_equal(2147483648LL, output.uint1int, NULL);
	zassert_true(output.wd_uint_present, NULL);
	zassert_equal(5, output.wd_uint, NULL);
	zassert_false(output.wd_uint64max_present, NULL);
	zassert_equal(UINT64_MAX, output.wd_uint64max, NULL);
	zassert_false(output.wd_int_present, NULL);
	zassert_equal(INT64_MIN, output.wd_int, NULL);
	zassert_false(output.wd_nint_present, NULL);
	zassert_equal(-2147483649LL, output.wd_nint, NULL);
}


ZTEST(cbor_decode_test5, test_float_range)
{
	const uint8_t payload_range1[] = {LIST(3),
		0xFA, 0xc0, 0x86, 0x66, 0x66, // -4.2
		0xFB, 0xC1, 0x58, 0xF5, 0xDA, 0x80, 0x00, 0x00, 0x00, // -6543210.0
		0xF9, 0x00, 0x00, // 0.0
		END
	};

	const uint8_t payload_range2[] = {LIST(3),
		0xF9, 0x3b, 0xff, // 1.0 - e
		0xFB, 0xbf, 0xef, 0xae, 0x14, 0x7a, 0xe1, 0x47, 0xae, // -0.99
		0xFA, 0x42, 0xc8, 0x00, 0x00, // 100.0
		END
	};

	const uint8_t payload_range3_inv[] = {LIST(3),
		0xFA, 0x3f, 0xf0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, // 1.0, should fail
		0xFB, 0xC1, 0x58, 0xF5, 0xDA, 0x80, 0x00, 0x00, 0x00, // -6543210.0
		0xF9, 0x00, 0x00, // 0.0
		END
	};

	const uint8_t payload_range4_inv[] = {LIST(3),
		0xFA, 0xc0, 0x86, 0x66, 0x66, // -4.2
		0xFB, 0xbf, 0xef, 0xae, 0x14, 0x7a, 0xe1, 0x47, 0xad, // -0.99 + e, should fail
		0xF9, 0x00, 0x00, // 0.0
		END
	};

	const uint8_t payload_range5_inv[] = {LIST(3),
		0xFA, 0xc0, 0x86, 0x66, 0x66, // -4.2
		0xFB, 0xC1, 0x58, 0xF5, 0xDA, 0x80, 0x00, 0x00, 0x00, // -6543210.0
		0xFA, 0x80, 0x00, 0x00, 0x01, // 0.0 - e, should fail
		END
	};

	struct FloatRange output;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_FloatRange(payload_range1, sizeof(payload_range1),
				&output, NULL), NULL);
	zassert_between_inclusive(output.min4to1, -4.2, 1.0, NULL);
	zassert_between_inclusive(output.min6milToMin1, -6543210.0, 0.99, NULL);
	zassert_between_inclusive(output.zeroTo100, 0.0, 100.0, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_FloatRange(payload_range2, sizeof(payload_range2),
				&output, NULL), NULL);
	zassert_between_inclusive(output.min4to1, -4.2, 1.0, NULL);
	zassert_between_inclusive(output.min6milToMin1, -6543210.0, 0.99, NULL);
	zassert_between_inclusive(output.zeroTo100, 0.0, 100.0, NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_FloatRange(payload_range3_inv, sizeof(payload_range3_inv),
				&output, NULL), NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_FloatRange(payload_range4_inv, sizeof(payload_range4_inv),
				&output, NULL), NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_FloatRange(payload_range5_inv, sizeof(payload_range5_inv),
				&output, NULL), NULL);
}


ZTEST(cbor_decode_test5, test_single)
{
	uint8_t payload_single0[] = {0x45, 'h', 'e', 'l', 'l', 'o'};
	uint8_t payload_single1[] = {0x18, 52};
	uint8_t payload_single2_inv[] = {0x18, 53};
	uint8_t payload_single3[] = {9};
	uint8_t payload_single4_inv[] = {10};
	struct zcbor_string result_bstr;
	uint8_t result_int;
	size_t out_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_SingleBstr(payload_single0, sizeof(payload_single0), &result_bstr, &out_len), NULL);
	zassert_equal(sizeof(payload_single0), out_len, NULL);
	zassert_equal(5, result_bstr.len, NULL);
	zassert_mem_equal(result_bstr.value, "hello", result_bstr.len, NULL);
	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, cbor_decode_SingleBstr(payload_single0, 5, &result_bstr, &out_len), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_SingleInt_uint52(payload_single1, sizeof(payload_single1), NULL, &out_len), NULL); // Result pointer not needed.
	zassert_equal(sizeof(payload_single1), out_len, NULL);
	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, cbor_decode_SingleInt_uint52(payload_single1, 1, NULL, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_SingleInt_uint52(payload_single2_inv, sizeof(payload_single2_inv), NULL, &out_len), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_SingleInt2(payload_single3, sizeof(payload_single3), &result_int, &out_len), NULL);
	zassert_equal(sizeof(payload_single3), out_len, NULL);
	zassert_equal(9, result_int, NULL);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_SingleInt2(payload_single4_inv, sizeof(payload_single4_inv), &result_int, &out_len), NULL);
}

ZTEST(cbor_decode_test5, test_unabstracted)
{
	uint8_t payload_unabstracted0[] = {LIST(2), 0x01, 0x03, END};
	uint8_t payload_unabstracted1[] = {LIST(2), 0x02, 0x04, END};
	uint8_t payload_unabstracted2_inv[] = {LIST(2), 0x03, 0x03, END};
	uint8_t payload_unabstracted3_inv[] = {LIST(2), 0x01, 0x01, END};
	struct Unabstracted result_unabstracted;
	size_t out_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Unabstracted(payload_unabstracted0,
					sizeof(payload_unabstracted0),
					&result_unabstracted, &out_len), NULL);
	zassert_equal(result_unabstracted.unabstractedunion1_choice,
			Unabstracted_unabstractedunion1_choice1_c, NULL);
	zassert_equal(result_unabstracted.unabstractedunion2_choice,
			Unabstracted_unabstractedunion2_uint3_c, NULL);
	zassert_equal(sizeof(payload_unabstracted0), out_len, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Unabstracted(payload_unabstracted1,
					sizeof(payload_unabstracted1),
					&result_unabstracted, &out_len), NULL);
	zassert_equal(result_unabstracted.unabstractedunion1_choice,
			Unabstracted_unabstractedunion1_choice2_c, NULL);
	zassert_equal(result_unabstracted.unabstractedunion2_choice,
			Unabstracted_unabstractedunion2_choice4_c, NULL);
	zassert_equal(sizeof(payload_unabstracted1), out_len, NULL);

	int ret = cbor_decode_Unabstracted(payload_unabstracted2_inv,
					sizeof(payload_unabstracted2_inv),
					&result_unabstracted, &out_len);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, ret, "%d\r\n", ret);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Unabstracted(payload_unabstracted3_inv,
					sizeof(payload_unabstracted3_inv),
					&result_unabstracted, &out_len), NULL);
}

ZTEST(cbor_decode_test5, test_quantity_range)
{
	uint8_t payload_qty_range1[] = {0xF5, 0xF5, 0xF5};
	uint8_t payload_qty_range2_inv[] = {0xF5, 0xF5};
	uint8_t payload_qty_range3[] = {0xF6, 0xF6, 0xF6, 0xF6, 0xF5, 0xF5, 0xF5, 0xF5, 0xF5, 0xF5};
	uint8_t payload_qty_range4_inv[] = {0xF6, 0xF6, 0xF6, 0xF6, 0xF6, 0xF5, 0xF5, 0xF5};
	struct QuantityRange result_qty_range;
	size_t out_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantityRange(payload_qty_range1,
					sizeof(payload_qty_range1),
					&result_qty_range, &out_len), NULL);
	zassert_equal(0, result_qty_range.upto4nils_count, NULL);
	zassert_equal(3, result_qty_range.from3true_count, NULL);
	zassert_equal(sizeof(payload_qty_range1), out_len, NULL);

	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_QuantityRange(payload_qty_range2_inv,
					sizeof(payload_qty_range2_inv),
					&result_qty_range, &out_len), NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantityRange(payload_qty_range3,
					sizeof(payload_qty_range3),
					&result_qty_range, &out_len), NULL);
	zassert_equal(4, result_qty_range.upto4nils_count, NULL);
	zassert_equal(6, result_qty_range.from3true_count, NULL);
	zassert_equal(sizeof(payload_qty_range3), out_len, NULL);

	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_QuantityRange(payload_qty_range4_inv,
					sizeof(payload_qty_range4_inv),
					&result_qty_range, &out_len), NULL);
}

ZTEST(cbor_decode_test5, test_nested_quantifiers)
{
	uint8_t payload_nested_qty1[] = {LIST(9), 0x01, 0x02, 0x03, 0xF5, 0x61, 'a', 0x61, 'b',
		0x40, 0x41, 'c', MAP(2), 0x01, 0xF6, 0x02, 0xF6, END END};
	uint8_t payload_nested_qty2[] = {LIST(5), 0x61, 'a', 0x61, 'b', 0x61, 'c', 0x61, 'd',
		MAP(0), END END};
	uint8_t payload_nested_qty3_inv[] = {LIST(4), 0x61, 'a', 0x61, 'b', 0x61, 'c',
		MAP(0), END END};
	uint8_t payload_nested_qty4_inv[] = {LIST(4), 0x61, 'a', 0x61, 'b', 0x40, MAP(0), END END};
	uint8_t payload_nested_qty5_inv[] = {LIST(3), 0x01, 0xF5, MAP(0), END END};
	struct NestedQuantifiers result;
	size_t out_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedQuantifiers(payload_nested_qty1,
					sizeof(payload_nested_qty1), &result, &out_len), NULL);
	zassert_equal(sizeof(payload_nested_qty1), out_len, NULL);
	zassert_equal(3, result.anyopt_count, NULL);
	zassert_equal(1, result.anyopt[0], NULL);
	zassert_equal(3, result.anyopt[2], NULL);
	zassert_true(result.optopt_present, NULL);
	zassert_true(result.optopt, NULL);
	zassert_equal(1, result.pairs_count, NULL);
	zassert_equal(2, result.pairs[0].tstr_count, NULL);
	zassert_zcbor_string(&result.pairs[0].tstr[0], "a", 1);
	zassert_zcbor_string(&result.pairs[0].tstr[1], "b", 1);
	zassert_true(result.optpair_present, NULL);
	zassert_equal(2, result.optpair.bstr_count, NULL);
	zassert_zcbor_string(&result.optpair.bstr[0], "", 0);
	zassert_zcbor_string(&result.optpair.bstr[1], "c", 1);
	zassert_equal(2, result.uintnil_count, NULL);
	zassert_equal(1, result.uintnil[0].uintnil_key, NULL);
	zassert_equal(2, result.uintnil[1].uintnil_key, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_NestedQuantifiers(payload_nested_qty2,
					sizeof(payload_nested_qty2), &result, &out_len), NULL);
	zassert_equal(sizeof(payload_nested_qty2), out_len, NULL);
	zassert_equal(0, result.anyopt_count, NULL);
	zassert_false(result.optopt_present, NULL);
	zassert_equal(2, result.pairs_count, NULL);
	zassert_zcbor_string(&result.pairs[1].tstr[0], "c", 1);
	zassert_zcbor_string(&result.pairs[1].tstr[1], "d", 1);
	zassert_false(result.optpair_present, NULL);
	zassert_equal(0, result.uintnil_count, NULL);

	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_NestedQuantifiers(payload_nested_qty3_inv,
					sizeof(payload_nested_qty3_inv), &result, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_NestedQuantifiers(payload_nested_qty4_inv,
					sizeof(payload_nested_qty4_inv), &result, &out_len), NULL);
	zassert_equal(ZCBOR_ERR_ITERATIONS, cbor_decode_NestedQuantifiers(payload_nested_qty5_inv,
					sizeof(payload_nested_qty5_inv), &result, &out_len), NULL);
}

ZTEST(cbor_decode_test5, test_doublemap)
{
	uint8_t payload_doublemap0[] = {MAP(2), 0x01, 0xA1, 0x01, 0x01, 0x02, 0xA1, 0x02, 0x02, END};
	uint8_t payload_doublemap1_inv[] = {MAP(2), 0x01, 0xA1, 0x01, 0x01, 0x02, 0xA1, 0x03, 0x02, END};
	struct DoubleMap result_doublemap;
	size_t out_len;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_DoubleMap(payload_doublemap0,
					sizeof(payload_doublemap0),
					&result_doublemap, &out_len), NULL);
	zassert_equal(result_doublemap.uintmap_count, 2, NULL);
	zassert_equal(result_doublemap.uintmap[0].uintmap_key, 1, NULL);
	zassert_true(result_doublemap.uintmap[0].MyKeys_m.uint1int_present, NULL);
	zassert_equal(result_doublemap.uintmap[0].MyKeys_m.uint1int, 1, NULL);
	zassert_false(result_doublemap.uintmap[0].MyKeys_m.uint2int_present, NULL);
	zassert_equal(result_doublemap.uintmap[1].uintmap_key, 2, NULL);
	zassert_false(result_doublemap.uintmap[1].MyKeys_m.uint1int_present, NULL);
	zassert_true(result_doublemap.uintmap[1].MyKeys_m.uint2int_present, NULL);
	zassert_equal(result_doublemap.uintmap[1].MyKeys_m.uint2int, 2, NULL);

	int ret = cbor_decode_DoubleMap(payload_doublemap1_inv,
					sizeof(payload_doublemap1_inv),
					&result_doublemap, &out_len);
	zassert_equal(ARR_ERR1, ret, "%s != %s\r\n", zcbor_error_str(ret), zcbor_error_str(ARR_ERR1));
}


#ifndef INFINITY
#define INFINITY (__builtin_inff())
#endif


ZTEST(cbor_decode_test5, test_floats)
{

	uint8_t floats_payload1[] = {LIST(7), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFA, 0x49, 0x96, 0xb4, 0x3f /* 1234567.89 */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFA, 0x40, 0x49, 0xe, 0x56 /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			0xFA, 0x39, 0x8d, 0x2c, 0xef /* 123/456789 */,
			0xFB, 0xbd, 0x50, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0 /* -2^(-42) */,
			END
	};

	uint8_t floats_payload2[] = {LIST(5), 0xF9, 0xfc, 0x0, /* -infinity */
			0xFA, 0xc7, 0xc0, 0xe6, 0xb7 /* -98765.4321 */,
			0xFB, 0x41, 0x32, 0xd6, 0x87, 0xe3, 0xd7, 0xa, 0x3d /* 1234567.89 */,
			0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			END
	};

	uint8_t floats_payload3[] = {LIST(5), 0xF9, 0x0, 0x1, /* 0.000000059604645 */
			0xFA, 0, 0, 0, 0 /* 0.0 */,
			0xFB, 0, 0, 0, 0, 0, 0, 0, 0 /* 0.0 */,
			0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			END
	};

	uint8_t floats_payload4[] = {LIST(6), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFA, 0x49, 0x96, 0xb4, 0x3f /* 1234567.89 */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			0xFB, 0x3f, 0x31, 0xa5, 0x9d, 0xe0, 0x0, 0x0, 0x0 /* 123/456789 */,
			END
	};

	uint8_t floats_payload5[] = {LIST(6), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFA, 0x49, 0x96, 0xb4, 0x3f /* 1234567.89 */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			0xF9, 0xc, 0x69 /* 123/456789 UNSUPPORTED SIZE */,
			END
	};

	uint8_t floats_payload6_inv[] = {LIST(5), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFB, 0x41, 0x32, 0xd6, 0x87, 0xe0, 0x0, 0x0, 0x0 /* 1234567.89 WRONG SIZE */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			END
	};

	uint8_t floats_payload7_inv[] = {LIST(5), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFA, 0x49, 0x96, 0xb4, 0x3f /* 1234567.89 */,
			0xFA, 0xc7, 0xc0, 0xe6, 0xb7 /* -98765.4321 WRONG SIZE */,
			0xFA, 0x40, 0x49, 0xe, 0x56 /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			END
	};

	uint8_t floats_payload8_inv[] = {LIST(5), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFA, 0x49, 0x96, 0xb4, 0x3f /* 1234567.89 */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFA, 0x40, 0x49, 0xe, 0x56 /* 3.1415 */,
			0xFA, 0x40, 0x2d, 0xf8, 0x4d /* 2.71828 WRONG SIZE */,
			END
	};

	uint8_t floats_payload9_inv[] = {LIST(5), 0xF9, 0x42, 0x48, /* 3.1415 */
			0xFA, 0x49, 0x96, 0xb4, 0x3f /* 1234567.89 */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFB, 0x40, 0x9, 0x21, 0xca, 0, 0, 0, 0 /* 3.1415 */,
			0xFB, 0x40, 0x5, 0xbf, 0x9, 0x95, 0xaa, 0xf7, 0x90 /* 2.71828 */,
			END
	};

	size_t num_decode;
	struct Floats result;
	int ret;
	float expected;

	ret = cbor_decode_Floats(floats_payload1, sizeof(floats_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\n", ret);
	zassert_equal(sizeof(floats_payload1), num_decode, NULL);
	zassert_equal((float)3.140625, result.float_16, NULL);
	zassert_equal((float)1234567.89, result.float_32, NULL);
	zassert_equal((double)-98765.4321, result.float_64, NULL);
	zassert_equal(2, result.floats_count, NULL);
	zassert_equal((double)(float)(123.0/456789.0), result.floats[0], NULL);
	zassert_equal((double)(-1.0/(1LL << 42)), result.floats[1], NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats(
		floats_payload2, sizeof(floats_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats_payload2), num_decode, NULL);
	zassert_equal((float)-INFINITY, result.float_16, NULL);
	zassert_equal((float)-98765.4321, result.float_32, NULL);
	zassert_equal((double)1234567.89, result.float_64, NULL);
	zassert_equal(0, result.floats_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats(
		floats_payload3, sizeof(floats_payload3), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats_payload3), num_decode, NULL);
	zassert_equal((float)0.000000059604645, result.float_16, NULL);
	zassert_equal((float)0.0, result.float_32, NULL);
	zassert_equal((double)0.0, result.float_64, NULL);
	zassert_equal(0, result.floats_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats(
		floats_payload4, sizeof(floats_payload4), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats_payload4), num_decode, NULL);
	zassert_equal((float)3.140625, result.float_16, NULL);
	zassert_equal((float)1234567.89, result.float_32, NULL);
	zassert_equal((double)-98765.4321, result.float_64, NULL);
	zassert_equal(1, result.floats_count, NULL);
	zassert_false((double)(123.0/456789.0) == result.floats[0], NULL);
	zassert_equal((double)(float)(123.0/456789.0), result.floats[0], NULL);

	ret = cbor_decode_Floats(
		floats_payload5, sizeof(floats_payload5), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\r\n", ret);
	zassert_equal(sizeof(floats_payload5), num_decode, NULL);
	zassert_equal((float)3.140625, result.float_16, NULL);
	zassert_equal((float)1234567.89, result.float_32, NULL);
	zassert_equal((double)-98765.4321, result.float_64, NULL);
	zassert_equal(1, result.floats_count, NULL);
	zassert_false((double)(123.0/456789.0) == result.floats[0], NULL);
	expected = 0.00026917458f; /* 0x398d2000 */
	zassert_equal((double)expected, result.floats[0], NULL);

	zassert_equal(ZCBOR_ERR_FLOAT_SIZE, cbor_decode_Floats(
		floats_payload6_inv, sizeof(floats_payload6_inv), &result, &num_decode), NULL);

	zassert_equal(ZCBOR_ERR_FLOAT_SIZE, cbor_decode_Floats(
		floats_payload7_inv, sizeof(floats_payload7_inv), &result, &num_decode), NULL);

	ret = cbor_decode_Floats(
		floats_payload8_inv, sizeof(floats_payload8_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_FLOAT_SIZE, ret, "%d\r\n", ret);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Floats(
		floats_payload9_inv, sizeof(floats_payload9_inv), &result, &num_decode), NULL);
}


/* Test using ranges (greater/less than) on floats. */
ZTEST(cbor_decode_test5, test_floats2)
{
	uint8_t floats2_payload1[] = {LIST(2),
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			0xFB, 0xbd, 0x50, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0 /* -2^(-42) */,
			END
	};
	uint8_t floats2_payload2[] = {LIST(2),
			0xFB, 0xbd, 0x50, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0 /* -2^(-42) */,
			0xFB, 0xc0, 0xc3, 0x88, 0x0, 0x0, 0x0, 0x0, 0x0 /* -10000 */,
			END
	};
	uint8_t floats2_payload3[] = {LIST(2),
			0xF9, 0xf0, 0xe2 /* -10000 */,
			0xFA, 0x39, 0x8d, 0x2c, 0xef /* 123/456789 */,
			END
	};
	uint8_t floats2_payload4_inv[] = {LIST(2),
			0xFA, 0x3f, 0x80, 0x0, 0x0 /* 1.0 */,
			0xFB, 0xc0, 0xc3, 0x88, 0x0, 0x0, 0x0, 0x0, 0x0 /* -10000 */,
			END
	};
	uint8_t floats2_payload5_inv[] = {LIST(2),
			0xF9, 0x3c, 0x0 /* 1.0 */,
			0xF9, 0xf0, 0xe2 /* -10000 */,
			END
	};
	uint8_t floats2_payload6_inv[] = {LIST(2),
			0xFB, 0xbd, 0x50, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0 /* -2^(-42) */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			END
	};

	size_t num_decode;
	struct Floats2 result;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats2(
		floats2_payload1, sizeof(floats2_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats2_payload1), num_decode, NULL);
	zassert_equal((double)-98765.4321, result.float_lt_1, NULL);
	zassert_equal((double)(-1.0/(1LL << 42)), result.float_ge_min_10000, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats2(
		floats2_payload2, sizeof(floats2_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats2_payload2), num_decode, NULL);
	zassert_equal((double)(-1.0/(1LL << 42)), result.float_lt_1, NULL);
	zassert_equal((double)-10000, result.float_ge_min_10000, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats2(
		floats2_payload3, sizeof(floats2_payload3), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats2_payload3), num_decode, NULL);
	zassert_equal((double)(-10000), result.float_lt_1, NULL);
	zassert_equal((double)(float)(123.0/456789.0), result.float_ge_min_10000, NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_Floats2(
		floats2_payload4_inv, sizeof(floats2_payload4_inv), &result, &num_decode), NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_Floats2(
		floats2_payload5_inv, sizeof(floats2_payload5_inv), &result, &num_decode), NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_Floats2(
		floats2_payload6_inv, sizeof(floats2_payload6_inv), &result, &num_decode), NULL);
}


/* Test float16-32 and float32-64 */
ZTEST(cbor_decode_test5, test_floats3)
{
	uint8_t floats3_payload1[] = {LIST(2),
			0xF9, 0xf0, 0xe2 /* -10000 */,
			0xFA, 0x39, 0x8d, 0x2c, 0xef /* 123/456789 */,
			END
	};
	uint8_t floats3_payload2[] = {LIST(2),
			0xFA, 0x3f, 0x80, 0x0, 0x0 /* 1.0 */,
			0xFB, 0xc0, 0xc3, 0x88, 0x0, 0x0, 0x0, 0x0, 0x0 /* -10000 */,
			END
	};
	uint8_t floats3_payload3_inv[] = {LIST(2),
			0xF9, 0x3c, 0x0 /* 1.0 */,
			0xF9, 0xf0, 0xe2 /* -10000 */,
			END
	};
	uint8_t floats3_payload4_inv[] = {LIST(2),
			0xFB, 0xbd, 0x50, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0 /* -2^(-42) */,
			0xFB, 0xc0, 0xf8, 0x1c, 0xd6, 0xe9, 0xe1, 0xb0, 0x8a /* -98765.4321 */,
			END
	};

	size_t num_decode;
	struct Floats3 result;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats3(
		floats3_payload1, sizeof(floats3_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats3_payload1), num_decode, NULL);
	zassert_equal((float)(-10000), result.float_16_32, NULL);
	zassert_equal((double)(float)(123.0/456789.0), result.float_32_64, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Floats3(
		floats3_payload2, sizeof(floats3_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(floats3_payload2), num_decode, NULL);
	zassert_equal((float)(1.0), result.float_16_32, NULL);
	zassert_equal((double)(-10000), result.float_32_64, NULL);

	zassert_equal(ZCBOR_ERR_FLOAT_SIZE, cbor_decode_Floats3(
		floats3_payload3_inv, sizeof(floats3_payload3_inv), &result, &num_decode), NULL);

	zassert_equal(ZCBOR_ERR_FLOAT_SIZE, cbor_decode_Floats3(
		floats3_payload4_inv, sizeof(floats3_payload4_inv), &result, &num_decode), NULL);
}

ZTEST(cbor_decode_test5, test_prelude)
{
	uint8_t prelude_payload1[] = {
		LIST3(25), 0x40 /* empty bstr */, 0x60 /* empty tstr */,
		0xC0, 0x6A, '2', '0', '2', '2', '-', '0', '2', '-', '2', '2' /* tdate */,
		0xC1, 0x1A, 0x62, 0x15, 0x5d, 0x6c /* time: 1645567340 */,
		0xFA, 0x40, 0x49, 0xe, 0x56 /* number: 3.1415 */,
		0xC2, 0x4A, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 /* 0x0102030405060708090A */,
		0xC3, 0x4A, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9 /* -0x0102030405060708090A */,
		0xC3, 0x4A, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9 /* -0x0102030405060708090A */,
		0 /* 0 (integer) */, 0,
		0xC4, LIST(2), 0x01, 0xC2, 0x4C, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, END /* decfrac: [1, 0x010000000000000000000001] */
		0xC5, LIST(2), 0x04, 0xC3, 0x4C, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, END /* bigfloat: [4, -0x020000000000000000000001] */
		0xD5, LIST(2), LIST(1), 0x41, 'a', END LIST(1), 0x41, 'b', END END /* eb64url: [['a']['b']] */
		0xD6, 0xF6, 0xD7, 0xF6,
		0xD8, 24, 0x41, 0x0 /* encoded-cbor: 0x0 */,
		0xD8, 32, 0x71,  'f', 't', 'p', ':', '/', '/', 'e', 'x', 'a', 'm', 'p', 'l', 'e', '.', 'c', 'o', 'm',
		0xD8, 33, 0x60, 0xD8, 34, 0x60,
		0xD8, 35, 0x62, '.', '*' /* regexp: ".*" */,
		0xD8, 36, 0x60, 0xD9, 0xd9, 0xf7, 0xF6,
		0xFA, 0x40, 0x49, 0xe, 0x56 /* 3.1415 */,
		0xFA, 0x40, 0x49, 0xe, 0x56 /* 3.1415 */,
		0xF6,
		END
	};

	struct Prelude result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Prelude(prelude_payload1, sizeof(prelude_payload1), &result, &num_decode), NULL);
}

/** Testing that the generated code correctly enforces the restrictions that are
 *  specified inside the .cbor statements. I.e. that it checks that the string and
 *  float values are correct.
*/
ZTEST(cbor_decode_test5, test_cbor_bstr)
{

// Length under 23/24
#ifdef TEST_INDEFINITE_LENGTH_ARRAYS
#define CBOR_BSTR_LEN1(len) (0x40 + len + 1)
#else
#define CBOR_BSTR_LEN1(len) (0x40 + len)
#endif

// Length between 23/24 and 254/255
#ifdef TEST_INDEFINITE_LENGTH_ARRAYS
#define CBOR_BSTR_LEN2(len) 0x58, (len + 1)
#else
#define CBOR_BSTR_LEN2(len) 0x58, len
#endif
	uint8_t cbor_bstr_payload1[] = {
		CBOR_BSTR_LEN2(33),
			LIST(4),
				0x46, 0x65, 'H', 'e', 'l', 'l', 'o',
				0x49, 0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
				0x4C, 0xC2, 0x4A, 0x42, 2, 3, 4, 5, 6, 7, 8, 9, 10 /* 0x4202030405060708090A */,
				0x41, 0xF6, /* nil */
			END
	};

	uint8_t cbor_bstr_payload2_inv[] = {
		CBOR_BSTR_LEN2(33),
			LIST(4),
				0x46, 0x65, 'Y', 'e', 'l', 'l', 'o',
				0x49, 0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
				0x4C, 0xC2, 0x4A, 0x42, 2, 3, 4, 5, 6, 7, 8, 9, 10 /* 0x4202030405060708090A */,
				0x41, 0xF6, /* nil */
			END
	};

	uint8_t cbor_bstr_payload3_inv[] = {
		CBOR_BSTR_LEN2(33),
			LIST(4),
				0x46, 0x65, 'H', 'e', 'l', 'l', 'o',
				0x49, 0xFB, 0x40, 0x9, 0x21, 0xca, 0, 0, 0, 0 /* 3.1415 */,
				0x4C, 0xC2, 0x4A, 0x42, 2, 3, 4, 5, 6, 7, 8, 9, 10 /* 0x4202030405060708090A */,
				0x41, 0xF6, /* nil */
			END
	};

	uint8_t cbor_bstr_payload4_inv[] = {
		CBOR_BSTR_LEN1(18),
			LIST(3),
				0x46, 0x65, 'H', 'e', 'l', 'l', 'o',
				0x49, 0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			END
	};

	uint8_t cbor_bstr_payload5_inv[] = {
		CBOR_BSTR_LEN1(18),
			LIST(2),
				0x46, 0x65, 'H', 'e', 'l', 'l', 'o',
				0x49, 0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
			END
	};

	uint8_t cbor_bstr_payload6_inv[] = {
		CBOR_BSTR_LEN2(33),
			LIST(4),
				0x46, 0x65, 'H', 'e', 'l', 'l', 'o',
				0x49, 0xFB, 0x40, 0x9, 0x21, 0xca, 0xc0, 0x83, 0x12, 0x6f /* 3.1415 */,
				0x4C, 0xC2, 0x4A, 0x42, 2, 3, 4, 5, 6, 7, 8, 9, 10 /* 0x4202030405060708090A */,
				0x41, 0xF5, /* true (wrong) */
			END
	};

	struct CBORBstr result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_CBORBstr(cbor_bstr_payload1, sizeof(cbor_bstr_payload1), &result, &num_decode), NULL);
	zassert_equal(&cbor_bstr_payload1[2], result.CBORBstr.value, NULL);
	zassert_equal(&cbor_bstr_payload1[21], result.big_uint_bstr.value, NULL);
	zassert_equal(&cbor_bstr_payload1[23], result.big_uint_bstr_cbor.value, NULL);

	int res = cbor_decode_CBORBstr(cbor_bstr_payload2_inv, sizeof(cbor_bstr_payload2_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%s\r\n", zcbor_error_str(res));

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_CBORBstr(cbor_bstr_payload3_inv, sizeof(cbor_bstr_payload3_inv), &result, &num_decode), NULL);

	res = cbor_decode_CBORBstr(cbor_bstr_payload4_inv, sizeof(cbor_bstr_payload4_inv), &result, &num_decode);
	zassert_equal(ARR_ERR3, res, "%s\r\n", zcbor_error_str(res));

	res = cbor_decode_CBORBstr(cbor_bstr_payload5_inv, sizeof(cbor_bstr_payload5_inv), &result, &num_decode);
	zassert_equal(ARR_ERR3, res, "%s\r\n", zcbor_error_str(res));

	res = cbor_decode_CBORBstr(cbor_bstr_payload6_inv, sizeof(cbor_bstr_payload6_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%s\r\n", zcbor_error_str(res));
}


/* The entry functions use the generated number of states, so the CborAny, CborNilUndef and
 * CborNestedAny cases fail with ZCBOR_ERR_NO_BACKUP_MEM if the backups needed for the bstrs are
 * not counted. CborSeqAny's contents have a count variable, so its backup was counted already. */
ZTEST(cbor_decode_test5, test_cbor_bstr_no_var)
{
	uint8_t any_payload1[] = {0x43, 0x62, 'a', 'b'};
	uint8_t any_payload2_inv[] = {0x42, 0x62, 'a'};
	uint8_t any_payload3_inv[] = {0x42, 0x01, 0x02};
	uint8_t nil_undef_payload1[] = {LIST(2), 0x41, 0xF6, 0x41, 0xF7, END};
	uint8_t nil_undef_payload2_inv[] = {LIST(2), 0x41, 0xF7, 0x41, 0xF6, END};
	uint8_t nested_any_payload1[] = {0x42, 0x41, 0xF6};
	uint8_t nested_any_payload2_inv[] = {0x42, 0x41, 0x18};
	uint8_t seq_any_payload1[] = {LIST(1), 0x44, 0x01, 0x41, 0x00, 0xF6, END};
	uint8_t seq_any_payload2_inv[] = {LIST(1), 0x42, 0x01, 0x18, END};

	struct zcbor_string any_result;
	struct CborNilUndef nil_undef_result;
	struct CborNestedAny nested_any_result;
	struct CborSeqAny seq_any_result;
	size_t num_decode;
	int res;

	res = cbor_decode_CborAny(any_payload1, sizeof(any_payload1), &any_result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(any_payload1), num_decode);
	zassert_equal(&any_payload1[1], any_result.value);
	zassert_equal(3, any_result.len);
	res = cbor_decode_CborAny(any_payload2_inv, sizeof(any_payload2_inv), &any_result, &num_decode);
	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, res, "%s\n", zcbor_error_str(res));
	res = cbor_decode_CborAny(any_payload3_inv, sizeof(any_payload3_inv), &any_result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, res, "%s\n", zcbor_error_str(res));

	res = cbor_decode_CborNilUndef(nil_undef_payload1, sizeof(nil_undef_payload1),
		&nil_undef_result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(nil_undef_payload1), num_decode);
	zassert_equal(&nil_undef_payload1[2], nil_undef_result.bstr.value);
	zassert_equal(1, nil_undef_result.bstr.len);
	zassert_equal(&nil_undef_payload1[4], nil_undef_result.CborUndefAlias_bstr.value);
	zassert_equal(1, nil_undef_result.CborUndefAlias_bstr.len);
	res = cbor_decode_CborNilUndef(nil_undef_payload2_inv, sizeof(nil_undef_payload2_inv),
		&nil_undef_result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%s\n", zcbor_error_str(res));

	res = cbor_decode_CborNestedAny(nested_any_payload1, sizeof(nested_any_payload1),
		&nested_any_result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(nested_any_payload1), num_decode);
	zassert_equal(&nested_any_payload1[1], nested_any_result.CborNestedAny.value);
	zassert_equal(2, nested_any_result.CborNestedAny.len);
	zassert_equal(&nested_any_payload1[2], nested_any_result.CborNestedAny_cbor.value);
	zassert_equal(1, nested_any_result.CborNestedAny_cbor.len);
	res = cbor_decode_CborNestedAny(nested_any_payload2_inv, sizeof(nested_any_payload2_inv),
		&nested_any_result, &num_decode);
	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, res, "%s\n", zcbor_error_str(res));

	res = cbor_decode_CborSeqAny(seq_any_payload1, sizeof(seq_any_payload1),
		&seq_any_result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(seq_any_payload1), num_decode);
	zassert_equal(&seq_any_payload1[2], seq_any_result.bstr.value);
	zassert_equal(4, seq_any_result.bstr.len);
	zassert_equal(3, seq_any_result.bstr_cbor_count);
	res = cbor_decode_CborSeqAny(seq_any_payload2_inv, sizeof(seq_any_payload2_inv),
		&seq_any_result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, res, "%s\n", zcbor_error_str(res));
}


/* The contents of a bstr .cbor of an alias of an entry type are not decoded, unless there is a
 * tag. */
ZTEST(cbor_decode_test5, test_cbor_entry_aliases)
{
	uint8_t payload[] = {LIST(5), 0x41, 0x05, 0x42, 0xD2, 0x06, 0x42, 0xD2, 0x07,
		0x42, 0xD3, 0x08, 0x42, 0xD4, 0x09, END};
	uint8_t payload_inv1[] = {LIST(5), 0x41, 0x05, 0x42, 0xD5, 0x06, 0x42, 0xD2, 0x07,
		0x42, 0xD3, 0x08, 0x42, 0xD4, 0x09, END};
	uint8_t payload_inv2[] = {LIST(5), 0x41, 0x05, 0x42, 0xD2, 0x06, 0x42, 0xD2, 0x07,
		0x42, 0xD5, 0x08, 0x42, 0xD4, 0x09, END};
	uint8_t payload_inv3[] = {LIST(5), 0x41, 0x05, 0x42, 0xD2, 0x06, 0x42, 0xD2, 0x07,
		0x42, 0xD3, 0x08, 0x42, 0xD5, 0x09, END};
	struct CborEntryAliases result;
	size_t num_decode;

	int res = cbor_decode_CborEntryAliases(payload, sizeof(payload), &result, &num_decode);

	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(payload), num_decode);
	zassert_equal(&payload[2], result.alias.value);
	zassert_equal(2, result.tagged_alias_count);
	zassert_equal(&payload[4], result.tagged_alias[0].tagged_alias.value);
	zassert_equal(6, result.tagged_alias[0].tagged_alias_cbor);
	zassert_equal(&payload[7], result.tagged_alias[1].tagged_alias.value);
	zassert_equal(2, result.tagged_alias[1].tagged_alias.len);
	zassert_equal(7, result.tagged_alias[1].tagged_alias_cbor);
	zassert_equal(8, result.tagged_cbor);
	zassert_equal(9, result.alias_tagged_cbor);

	/* Wrong tags. */
	res = cbor_decode_CborEntryAliases(payload_inv1, sizeof(payload_inv1), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_ITERATIONS, res, "%s\n", zcbor_error_str(res));
	res = cbor_decode_CborEntryAliases(payload_inv2, sizeof(payload_inv2), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%s\n", zcbor_error_str(res));
	res = cbor_decode_CborEntryAliases(payload_inv3, sizeof(payload_inv3), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%s\n", zcbor_error_str(res));
}


/* The contents of a bstr .cbor of an entry type with a quantifier are not decoded either, so
 * contents that don't match the entry type are accepted. */
ZTEST(cbor_decode_test5, test_cbor_entry_quant)
{
	uint8_t payload1[] = {LIST(2), 0x42, 0xF6, 0xF6, 0x40, END};
	uint8_t payload2[] = {LIST(2), 0x42, 0xF6, 0x01, 0x41, 0x0A, END};
	struct CborEntryQuant result;
	size_t num_decode;
	int res;

	res = cbor_decode_CborEntryQuant(payload1, sizeof(payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(payload1), num_decode);
	zassert_equal(&payload1[2], result.nil_seq.value);
	zassert_equal(2, result.nil_seq.len);
	zassert_equal(0, result.opt_alias.len);

	res = cbor_decode_CborEntryQuant(payload2, sizeof(payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(payload2), num_decode);
	zassert_equal(&payload2[2], result.nil_seq.value);
	zassert_equal(&payload2[5], result.opt_alias.value);
	zassert_equal(1, result.opt_alias.len);
}


/* A quantified reference to a type that stores nothing still has its count or "present"
 * member, and the contents are checked. */
ZTEST(cbor_decode_test5, test_cbor_quant_ref)
{
	uint8_t payload1[] = {LIST(3), 0x42, 0xF7, 0xF7, 0x41, 0xF7,
		0x44, 0xD5, 0xF6, 0xD5, 0xF6, END};
	uint8_t payload2[] = {LIST(3), 0x40, 0x40, 0x40, END};
	uint8_t payload3_inv[] = {LIST(3), 0x42, 0xF7, 0xF6, 0x40, 0x40, END};
	uint8_t payload4_inv[] = {LIST(3), 0x40, 0x41, 0xF6, 0x40, END};
	uint8_t payload5_inv[] = {LIST(3), 0x40, 0x40, 0x42, 0xD6, 0xF6, END};
	uint8_t payload6_inv[] = {LIST(3), 0x40, 0x40, 0x41, 0xF6, END};
	struct CborQuantRef result;
	size_t num_decode;
	int res;

	res = cbor_decode_CborQuantRef(payload1, sizeof(payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(payload1), num_decode);
	zassert_equal(&payload1[2], result.seq.value);
	zassert_equal(2, result.seq_cbor_count);
	zassert_true(result.opt_cbor_present);
	zassert_equal(&payload1[7], result.tagged.value);
	zassert_equal(4, result.tagged.len);
	zassert_equal(2, result.tagged_cbor_count);

	res = cbor_decode_CborQuantRef(payload2, sizeof(payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(payload2), num_decode);
	zassert_equal(0, result.seq_cbor_count);
	zassert_false(result.opt_cbor_present);
	zassert_equal(0, result.tagged_cbor_count);

	/* nil instead of undefined: the repetition stops at the nil, so the bstr is not consumed. */
	res = cbor_decode_CborQuantRef(payload3_inv, sizeof(payload3_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, res, "%s\n", zcbor_error_str(res));
	res = cbor_decode_CborQuantRef(payload4_inv, sizeof(payload4_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, res, "%s\n", zcbor_error_str(res));
	/* Wrong tag, and no tag. */
	res = cbor_decode_CborQuantRef(payload5_inv, sizeof(payload5_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, res, "%s\n", zcbor_error_str(res));
	res = cbor_decode_CborQuantRef(payload6_inv, sizeof(payload6_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, res, "%s\n", zcbor_error_str(res));
}


/* The contents of quantified bstr .cbor nil/undefined/any must be checked too. */
ZTEST(cbor_decode_test5, test_cbor_bstr_no_var_quant)
{
	uint8_t nil_payload1[] = {LIST(2), 0x41, 0xF6, 0x41, 0xF6, END};
	uint8_t nil_payload2_inv[] = {LIST(2), 0x41, 0xF6, 0x41, 0xF5, END};
	uint8_t undef_payload1[] = {LIST(1), 0x41, 0xF7, END};
	uint8_t undef_payload2_inv[] = {LIST(1), 0x41, 0xF6, END};
	uint8_t any_payload1[] = {LIST(2), 0x41, 0x01, 0x42, 0x61, 'a', END};
	uint8_t any_payload2_inv[] = {LIST(1), 0x42, 0x01, 0x02, END};

	struct CborQuantNil nil_result;
	struct CborQuantUndef undef_result;
	struct CborQuantAny any_result;
	size_t num_decode;
	int res;

	res = cbor_decode_CborQuantNil(nil_payload1, sizeof(nil_payload1), &nil_result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(nil_payload1), num_decode);
	zassert_equal(2, nil_result.bstr_count);
	zassert_equal(&nil_payload1[4], nil_result.bstr[1].value);
	zassert_equal(1, nil_result.bstr[1].len);
	res = cbor_decode_CborQuantNil(nil_payload2_inv, sizeof(nil_payload2_inv), &nil_result,
		&num_decode);
	zassert_equal(ARR_ERR1, res, "%s\n", zcbor_error_str(res));

	res = cbor_decode_CborQuantUndef(undef_payload1, sizeof(undef_payload1), &undef_result,
		&num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(undef_payload1), num_decode);
	zassert_true(undef_result.CborUndefAlias_bstr_present);
	res = cbor_decode_CborQuantUndef(undef_payload2_inv, sizeof(undef_payload2_inv),
		&undef_result, &num_decode);
	zassert_equal(ARR_ERR1, res, "%s\n", zcbor_error_str(res));

	res = cbor_decode_CborQuantAny(any_payload1, sizeof(any_payload1), &any_result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(any_payload1), num_decode);
	zassert_equal(2, any_result.bstr_count);
	res = cbor_decode_CborQuantAny(any_payload2_inv, sizeof(any_payload2_inv), &any_result,
		&num_decode);
	zassert_equal(ZCBOR_ERR_ITERATIONS, res, "%s\n", zcbor_error_str(res));
}


/* The contents of named bstr .cbor nil/any types must be checked too. */
ZTEST(cbor_decode_test5, test_cbor_named_no_var)
{
	uint8_t payload1[] = {LIST(3), 0x41, 0xF6, 0x41, 0x01, 0x42, 0x61, 'a', END};
	uint8_t payload2_inv[] = {LIST(1), 0x41, 0xF5, END};
	uint8_t payload3_inv[] = {LIST(2), 0x41, 0xF6, 0x42, 0x01, 0x02, END};
	struct CborNamedNoVar result;
	size_t num_decode;
	int res;

	res = cbor_decode_CborNamedNoVar(payload1, sizeof(payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(payload1), num_decode);
	zassert_equal(&payload1[2], result.CborNilType_m.value);
	zassert_equal(2, result.CborAnyType_m_count);
	zassert_equal(&payload1[6], result.CborAnyType_m[1].value);
	zassert_equal(2, result.CborAnyType_m[1].len);

	res = cbor_decode_CborNamedNoVar(payload2_inv, sizeof(payload2_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, res, "%s\n", zcbor_error_str(res));
	res = cbor_decode_CborNamedNoVar(payload3_inv, sizeof(payload3_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, res, "%s\n", zcbor_error_str(res));
}


ZTEST(cbor_decode_test5, test_map_length)
{
	uint8_t map_length_payload1[] = {MAP(2),
		0x61, 'r', 0x01,
		0x61, 'm', 0x46, 1, 2, 3, 4, 5, 6, END
	};
	uint8_t map_length_payload2[] = {MAP(3),
		0x61, 'r', 0x01,
		0x61, 'm', 0x46, 1, 2, 3, 4, 5, 6,
		0x61, 'e', LIST(0), END END
	};
	uint8_t map_length_payload3[] = {MAP(3),
		0x61, 'r', 0x01,
		0x61, 'm', 0x46, 1, 2, 3, 4, 5, 6,
		0x61, 'e', LIST(1), 0x50, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, 1, END END
	};
	uint8_t map_length_payload4[] = {MAP(3),
		0x61, 'r', 0x01,
		0x61, 'm', 0x46, 1, 2, 3, 4, 5, 6,
		0x61, 'e', LIST(2), 0x50, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, 1,
			0x50, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, 1, END END
	};
	uint8_t map_length_payload5_inv[] = {MAP(2),
		0x61, 'r', 0x01,
		0x61, 'm', 0x45, 1, 2, 3, 4, 5, END
	};
	uint8_t map_length_payload6_inv[] = {MAP(3),
		0x61, 'r', 0x01,
		0x61, 'm', 0x46, 1, 2, 3, 4, 5, 6,
		0x61, 'e', LIST(2), 0x50, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, 1,
			0x49, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, END END
	};
	uint8_t map_length_payload7_inv[] = {MAP(3),
		0x61, 'r', 0x01,
		0x61, 'm', 0x46, 1, 2, 3, 4, 5, 6,
		0x61, 'e', LIST(2), 0x51, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, 1, 0,
			0x50, 8, 7, 6, 5, 4, 3, 2, 1, 8, 7, 6, 5, 4, 3, 2, 1, END END
	};

	struct MapLength result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapLength(map_length_payload1,
		sizeof(map_length_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_length_payload1), num_decode, NULL);
	zassert_false(result.end_device_array_present, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapLength(map_length_payload2,
		sizeof(map_length_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_length_payload2), num_decode, NULL);
	zassert_true(result.end_device_array_present, NULL);
	zassert_equal(0, result.end_device_array.uuid_m_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapLength(map_length_payload3,
		sizeof(map_length_payload3), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_length_payload3), num_decode, NULL);
	zassert_true(result.end_device_array_present, NULL);
	zassert_equal(1, result.end_device_array.uuid_m_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapLength(map_length_payload4,
		sizeof(map_length_payload4), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_length_payload4), num_decode, NULL);
	zassert_true(result.end_device_array_present, NULL);
	zassert_equal(2, result.end_device_array.uuid_m_count, NULL);
	zassert_equal(16, result.end_device_array.uuid_m[0].len, NULL);
	zassert_equal(16, result.end_device_array.uuid_m[1].len, NULL);
	zassert_equal(8, result.end_device_array.uuid_m[1].value[8], NULL);

	zassert_equal(ZCBOR_ERR_WRONG_RANGE, cbor_decode_MapLength(map_length_payload5_inv,
		sizeof(map_length_payload5_inv), &result, &num_decode), NULL);

	int err = cbor_decode_MapLength(map_length_payload6_inv,
		sizeof(map_length_payload6_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, err, "%d\r\n", err);

	err = cbor_decode_MapLength(map_length_payload7_inv,
		sizeof(map_length_payload7_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, err, "%d\r\n", err);
}


/* UnionInt1 will be optimized, while UnionInt2 won't because it contains a separate type
   (Structure_One) which prevents it from being optimized. */
ZTEST(cbor_decode_test5, test_union_int)
{
	uint8_t union_int_payload1[] = {LIST(2),
		0x05, 0x6E, 'T', 'h', 'i', 's', ' ', 'i', 's', ' ', 'a', ' ', 'f', 'i', 'v', 'e',
		END
	};
	uint8_t union_int_payload2[] = {LIST(2),
		0x19, 0x03, 0xE8, 0x50, 'T', 'h', 'i', 's', ' ', 'i', 's', ' ', 't', 'h', 'o', 'u', 's', 'a', 'n', 'd',
		END
	};
	uint8_t union_int_payload3[] = {LIST(3),
		0x3A, 0x00, 0x01, 0x86, 0x9F, 0xF6, 0x01,
		END
	};
	uint8_t union_int_payload4_inv[] = {LIST(3),
		0x3A, 0x00, 0x01, 0x86, 0x9F, 0xF7, 0x01,
		END
	};
	uint8_t union_int_payload5_inv[] = {LIST(2),
		0x24, 0x6E, 'T', 'h', 'i', 's', ' ', 'i', 's', ' ', 'a', ' ', 'f', 'i', 'v', 'e',
		END
	};
	uint8_t union_int_payload6[] = {LIST(2),
		0x01, 0x42, 'h', 'i',
		END
	};
	struct UnionInt1 result1;
	struct UnionInt2 result2;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionInt1(union_int_payload1,
		sizeof(union_int_payload1), &result1, &num_decode), NULL);
	zassert_equal(sizeof(union_int_payload1), num_decode, NULL);
	zassert_equal(result1.Union_choice, UnionInt1_union_uint1_l_c, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionInt2(union_int_payload1,
		sizeof(union_int_payload1), &result2, &num_decode), NULL);
	zassert_equal(sizeof(union_int_payload1), num_decode, NULL);
	zassert_equal(result2.Union_choice, union_uint5_l_c, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionInt1(union_int_payload2,
		sizeof(union_int_payload2), &result1, &num_decode), NULL);
	zassert_equal(sizeof(union_int_payload2), num_decode, NULL);
	zassert_equal(result1.Union_choice, UnionInt1_union_uint2_l_c, NULL);
	zassert_equal(result1.bstr.len, 16, NULL);
	zassert_mem_equal(result1.bstr.value, "This is thousand", 16, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionInt2(union_int_payload2,
		sizeof(union_int_payload2), &result2, &num_decode), NULL);
	zassert_equal(sizeof(union_int_payload2), num_decode, NULL);
	zassert_equal(result2.Union_choice, union_uint1000_l_c, NULL);
	zassert_equal(result2.bstr.len, 16, NULL);
	zassert_mem_equal(result2.bstr.value, "This is thousand", 16, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionInt1(union_int_payload3,
		sizeof(union_int_payload3), &result1, &num_decode), NULL);
	zassert_equal(sizeof(union_int_payload3), num_decode, NULL);
	zassert_equal(result1.Union_choice, UnionInt1_union_uint3_l_c, NULL);
	zassert_equal(result1.number_m.number_choice, number_int_c, NULL);
	zassert_equal(result1.number_m.Int, 1, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionInt2(union_int_payload3,
		sizeof(union_int_payload3), &result2, &num_decode), NULL);
	zassert_equal(sizeof(union_int_payload3), num_decode, NULL);
	zassert_equal(result2.Union_choice, union_nint100000_l_c, NULL);
	zassert_equal(result2.number_m.number_choice, number_int_c, NULL);
	zassert_equal(result2.number_m.Int, 1, NULL);

	int err = cbor_decode_UnionInt2(union_int_payload6,
		sizeof(union_int_payload6), &result2, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%d\r\n", err);
	zassert_equal(sizeof(union_int_payload6), num_decode, NULL);
	zassert_equal(result2.Union_choice, UnionInt2_union_Structure_One_m_c, NULL);
	zassert_equal(result2.Structure_One_m.some_array.len, 2, NULL);
	zassert_mem_equal(result2.Structure_One_m.some_array.value, "hi", 2, NULL);

	err = cbor_decode_UnionInt1(union_int_payload4_inv,
		sizeof(union_int_payload4_inv), &result1, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, err, "%d\r\n", err);

	err = cbor_decode_UnionInt2(union_int_payload4_inv,
		sizeof(union_int_payload4_inv), &result2, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, err, "%d\r\n", err);

	err = cbor_decode_UnionInt1(union_int_payload5_inv,
		sizeof(union_int_payload5_inv), &result1, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, err, "%d\r\n", err);

	err = cbor_decode_UnionInt2(union_int_payload5_inv,
		sizeof(union_int_payload5_inv), &result2, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, err, "%d\r\n", err);
}


/* The union members start with integers, but the integers are optional or repeated.
 * CDDL choices are tried in order (RFC 8610 Appendix A), so an earlier member that matches nothing wins.
 */
ZTEST(cbor_decode_test5, test_union_int_quantified)
{
	uint8_t union_int_opt1_payload1[] = {MAP(0), END};
	uint8_t union_int_opt1_payload2[] = {MAP(1), 0x01, 0x05, END};
	uint8_t union_int_opt1_payload3_inv[] = {MAP(1), 0x01, 0xF5, END};
	uint8_t union_int_opt1_payload4_inv[] = {MAP(1), 0x02, 0xF5, END};
	uint8_t union_int_opt2_payload1[] = {MAP(0), END};
	uint8_t union_int_opt2_payload2[] = {MAP(1), 0x03, 0x05, END};
	uint8_t union_int_opt2_payload3_inv[] = {MAP(1), 0x04, 0xF5, END};
	uint8_t union_int_opt2_payload4_inv[] = {MAP(1), 0x04, 0x05, END};
	uint8_t union_int_rep_payload1[] = {MAP(1), 0x05, 0x05, END};
	uint8_t union_int_rep_payload2[] = {MAP(0), END};
	uint8_t union_int_rep_payload3[] = {MAP(1), 0x06, 0xF5, END};
	uint8_t union_int_rep_payload4[] = {MAP(2), 0x06, 0xF5, 0x06, 0xF4, END};
	uint8_t union_int_opt_list_payload1[] = {LIST(0), END};
	uint8_t union_int_opt_list_payload2[] = {LIST(2), 0x07, 0x05, END};
	uint8_t union_int_opt_list_payload3_inv[] = {LIST(2), 0x08, 0xF5, END};
	uint8_t union_int_opt_group_payload1[] = {MAP(0), END};
	uint8_t union_int_opt_group_payload2[] = {MAP(2), 0x09, 0x05, 0x0A, 0x20, END};
	uint8_t union_int_opt_group_payload3_inv[] = {MAP(1), 0x0B, 0xF5, END};
	struct UnionIntOpt1 result_opt1;
	struct UnionIntOpt2 result_opt2;
	struct UnionIntRep result_rep;
	struct UnionIntOptList result_opt_list;
	struct UnionIntOptGroup result_opt_group;
	size_t num_decode;
	int err;

	err = cbor_decode_UnionIntOpt1(union_int_opt1_payload1,
		sizeof(union_int_opt1_payload1), &result_opt1, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt1_payload1), num_decode);
	zassert_equal(union_uint1uint_c, result_opt1.Union_choice);
	zassert_false(result_opt1.uint1uint_present);

	err = cbor_decode_UnionIntOpt1(union_int_opt1_payload2,
		sizeof(union_int_opt1_payload2), &result_opt1, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt1_payload2), num_decode);
	zassert_equal(union_uint1uint_c, result_opt1.Union_choice);
	zassert_true(result_opt1.uint1uint_present);
	zassert_equal(5, result_opt1.uint1uint);

	err = cbor_decode_UnionIntOpt1(union_int_opt1_payload3_inv,
		sizeof(union_int_opt1_payload3_inv), &result_opt1, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));

	err = cbor_decode_UnionIntOpt1(union_int_opt1_payload4_inv,
		sizeof(union_int_opt1_payload4_inv), &result_opt1, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));

	err = cbor_decode_UnionIntOpt2(union_int_opt2_payload1,
		sizeof(union_int_opt2_payload1), &result_opt2, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt2_payload1), num_decode);
	zassert_equal(union_uint3uint_c, result_opt2.Union_choice);
	zassert_false(result_opt2.uint3uint_present);

	err = cbor_decode_UnionIntOpt2(union_int_opt2_payload2,
		sizeof(union_int_opt2_payload2), &result_opt2, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt2_payload2), num_decode);
	zassert_equal(union_uint3uint_c, result_opt2.Union_choice);
	zassert_true(result_opt2.uint3uint_present);
	zassert_equal(5, result_opt2.uint3uint);

	err = cbor_decode_UnionIntOpt2(union_int_opt2_payload3_inv,
		sizeof(union_int_opt2_payload3_inv), &result_opt2, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));

	err = cbor_decode_UnionIntOpt2(union_int_opt2_payload4_inv,
		sizeof(union_int_opt2_payload4_inv), &result_opt2, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));

	err = cbor_decode_UnionIntRep(union_int_rep_payload1,
		sizeof(union_int_rep_payload1), &result_rep, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_rep_payload1), num_decode);
	zassert_equal(union_uint5uint_c, result_rep.Union_choice);
	zassert_equal(5, result_rep.uint5uint);

	err = cbor_decode_UnionIntRep(union_int_rep_payload2,
		sizeof(union_int_rep_payload2), &result_rep, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_rep_payload2), num_decode);
	zassert_equal(union_uint6bool_c, result_rep.Union_choice);
	zassert_equal(0, result_rep.uint6bool_count);

	err = cbor_decode_UnionIntRep(union_int_rep_payload3,
		sizeof(union_int_rep_payload3), &result_rep, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_rep_payload3), num_decode);
	zassert_equal(union_uint6bool_c, result_rep.Union_choice);
	zassert_equal(1, result_rep.uint6bool_count);
	zassert_true(result_rep.uint6bool[0]);

	err = cbor_decode_UnionIntRep(union_int_rep_payload4,
		sizeof(union_int_rep_payload4), &result_rep, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_rep_payload4), num_decode);
	zassert_equal(union_uint6bool_c, result_rep.Union_choice);
	zassert_equal(2, result_rep.uint6bool_count);
	zassert_true(result_rep.uint6bool[0]);
	zassert_false(result_rep.uint6bool[1]);

	err = cbor_decode_UnionIntOptList(union_int_opt_list_payload1,
		sizeof(union_int_opt_list_payload1), &result_opt_list, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt_list_payload1), num_decode);
	zassert_equal(union_uint7_l_c, result_opt_list.Union_choice);
	zassert_false(result_opt_list.uint7_l_present);

	err = cbor_decode_UnionIntOptList(union_int_opt_list_payload2,
		sizeof(union_int_opt_list_payload2), &result_opt_list, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt_list_payload2), num_decode);
	zassert_equal(union_uint7_l_c, result_opt_list.Union_choice);
	zassert_true(result_opt_list.uint7_l_present);
	zassert_equal(5, result_opt_list.uint7_l.uint);

	err = cbor_decode_UnionIntOptList(union_int_opt_list_payload3_inv,
		sizeof(union_int_opt_list_payload3_inv), &result_opt_list, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));

	err = cbor_decode_UnionIntOptGroup(union_int_opt_group_payload1,
		sizeof(union_int_opt_group_payload1), &result_opt_group, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt_group_payload1), num_decode);
	zassert_equal(union_uint9uint_l_c, result_opt_group.Union_choice);
	zassert_false(result_opt_group.uint9uint_present);
	zassert_false(result_opt_group.uint10int_present);

	err = cbor_decode_UnionIntOptGroup(union_int_opt_group_payload2,
		sizeof(union_int_opt_group_payload2), &result_opt_group, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(union_int_opt_group_payload2), num_decode);
	zassert_equal(union_uint9uint_l_c, result_opt_group.Union_choice);
	zassert_true(result_opt_group.uint9uint_present);
	zassert_equal(5, result_opt_group.uint9uint);
	zassert_true(result_opt_group.uint10int_present);
	zassert_equal(-1, result_opt_group.uint10int);

	err = cbor_decode_UnionIntOptGroup(union_int_opt_group_payload3_inv,
		sizeof(union_int_opt_group_payload3_inv), &result_opt_group, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));
}


/* The first member fails after consuming the tstr, so the optional second member must start over
 * from the beginning, where it is absent. Then the list has elements left over. */
ZTEST(cbor_decode_test5, test_union_int_opt_after_fail)
{
	uint8_t payload1[] = {LIST(2), 0x61, 'a', 0xF5, END};
	uint8_t payload2[] = {LIST(2), 0x0C, 0x05, END};
	uint8_t payload3[] = {LIST(0), END};
	uint8_t payload4_inv[] = {LIST(3), 0x61, 'a', 0x0C, 0x05, END};
	struct UnionIntOptAfterFail result;
	size_t num_decode;
	int err;

	err = cbor_decode_UnionIntOptAfterFail(payload1, sizeof(payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(payload1), num_decode);
	zassert_equal(union_uoaf_tstr_l_c, result.Union_choice);
	zassert_equal(1, result.uoaf_tstr.len);
	zassert_mem_equal("a", result.uoaf_tstr.value, 1);
	zassert_true(result.uoaf_bool);

	err = cbor_decode_UnionIntOptAfterFail(payload2, sizeof(payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(payload2), num_decode);
	zassert_equal(union_uint12_l_c, result.Union_choice);
	zassert_true(result.uint12_l_present);
	zassert_equal(5, result.uint12_l.uint);

	err = cbor_decode_UnionIntOptAfterFail(payload3, sizeof(payload3), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(payload3), num_decode);
	zassert_equal(union_uint12_l_c, result.Union_choice);
	zassert_false(result.uint12_l_present);

	err = cbor_decode_UnionIntOptAfterFail(payload4_inv, sizeof(payload4_inv), &result,
		&num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));
}


ZTEST(cbor_decode_test5, test_intmax)
{
	uint8_t intmax1_payload1[] = {LIST(C),
		0x38, 0x7F, 0x18, 0x7F, 0x18, 0xFF,
		0x39, 0x7F, 0xFF,
		0x19, 0x7F, 0xFF,
		0x19, 0xFF, 0xFF,
		0x3A, 0x7F, 0xFF, 0xFF, 0xFF,
		0x1A, 0x7F, 0xFF, 0xFF, 0xFF,
		0x1A, 0xFF, 0xFF, 0xFF, 0xFF,
		0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
		0x1B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
		0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
		END
	};
	uint8_t intmax2_payload1[] = {LIST(8),
		0x38, 0x7F, 0x0,
		0x39, 0x7F, 0xFF,
		0x0,
		0x3A, 0x7F, 0xFF, 0xFF, 0xFF,
		0x0,
		0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
		0x0,
		END
	};
	uint8_t intmax2_payload2[] = {LIST(8),
		0x18, 0x7F, 0x18, 0xFF,
		0x19, 0x7F, 0xFF,
		0x19, 0xFF, 0xFF,
		0x1A, 0x7F, 0xFF, 0xFF, 0xFF,
		0x1A, 0xFF, 0xFF, 0xFF, 0xFF,
		0x1B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
		0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
		END
	};
	uint8_t intmax3_payload1[] = {LIST(3),
		0x18, 254,
		0x19, 0xFF, 0xFE,
		MAP(1),
			0x38, 127,
			0x58, 127,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
			0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
		END
		END
	};


	struct Intmax2 result2;
	struct Intmax3 result3;
	struct Intmax4 result4;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Intmax1(intmax1_payload1,
		sizeof(intmax1_payload1), NULL, &num_decode), NULL);
	zassert_equal(sizeof(intmax1_payload1), num_decode, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Intmax2(intmax2_payload1,
		sizeof(intmax2_payload1), &result2, &num_decode), NULL);
	zassert_equal(sizeof(intmax2_payload1), num_decode, NULL);
	zassert_equal(result2.INT_8, INT8_MIN, NULL);
	zassert_equal(result2.UINT_8, 0, NULL);
	zassert_equal(result2.INT_16, INT16_MIN, NULL);
	zassert_equal(result2.UINT_16, 0, NULL);
	zassert_equal(result2.INT_32, INT32_MIN, NULL);
	zassert_equal(result2.UINT_32, 0, NULL);
	zassert_equal(result2.INT_64, INT64_MIN, NULL);
	zassert_equal(result2.UINT_64, 0, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Intmax2(intmax2_payload2,
		sizeof(intmax2_payload2), &result2, &num_decode), NULL);
	zassert_equal(sizeof(intmax2_payload2), num_decode, NULL);
	zassert_equal(result2.INT_8, INT8_MAX, NULL);
	zassert_equal(result2.UINT_8, UINT8_MAX, NULL);
	zassert_equal(result2.INT_16, INT16_MAX, NULL);
	zassert_equal(result2.UINT_16, UINT16_MAX, NULL);
	zassert_equal(result2.INT_32, INT32_MAX, NULL);
	zassert_equal(result2.UINT_32, UINT32_MAX, NULL);
	zassert_equal(result2.INT_64, INT64_MAX, NULL);
	zassert_equal(result2.UINT_64, UINT64_MAX, NULL);

	int res = cbor_decode_Intmax3(intmax3_payload1,
		sizeof(intmax3_payload1), &result3, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, res, "%s\n", zcbor_error_str(res));
	zassert_equal(sizeof(intmax3_payload1), num_decode, NULL);
	zassert_equal(result3.Union_choice, Intmax3_union_uint254_c, NULL);
	zassert_equal(result3.Int, 65534, NULL);
	zassert_equal(result3.nint128bstr.len, 127, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Intmax4(intmax1_payload1,
		sizeof(intmax1_payload1), &result4, &num_decode), NULL);
	zassert_equal(sizeof(intmax1_payload1), num_decode, NULL);
	zassert_equal(result4.INT_8_MIN_count, 1, NULL);
	zassert_equal(result4.INT_8_MAX_count, 1, NULL);
	zassert_equal(result4.UINT_8_MAX_count, 1, NULL);
	zassert_equal(result4.INT_16_MIN_count, 1, NULL);
	zassert_equal(result4.INT_16_MAX_count, 1, NULL);
	zassert_equal(result4.UINT_16_MAX_count, 1, NULL);
	zassert_equal(result4.INT_32_MIN_count, 1, NULL);
	zassert_equal(result4.INT_32_MAX_count, 1, NULL);
	zassert_equal(result4.UINT_32_MAX_count, 1, NULL);
	zassert_equal(result4.INT_64_MIN_count, 1, NULL);
	zassert_equal(result4.INT_64_MAX_count, 1, NULL);
	zassert_equal(result4.UINT_64_MAX_count, 1, NULL);
}


/* Test that zcbor generates variable names that don't contain unsupported characters. */
ZTEST(cbor_decode_test5, test_invalid_identifiers)
{
	struct InvalidIdentifiers result;
	uint8_t invalid_identifiers_payload1[] = {
		LIST(3),
		0x64, '1', 'o', 'n', 'e',
		0x02, /* Ø */
		0x67, '{', '[', 'a', '-', 'z', ']', '}',
		END
	};

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_InvalidIdentifiers(invalid_identifiers_payload1,
		sizeof(invalid_identifiers_payload1), &result, NULL), NULL);
	zassert_true(result._1one_tstr_present, NULL);
	zassert_true(result.__present, NULL);
	zassert_true(result.a_z_tstr_present, NULL);
}


ZTEST(cbor_decode_test5, test_uint64_list)
{
	uint8_t uint64_list_payload1[] = {LIST(8),
		0x10,
		0x18, 0x20,
		0x19, 0x12, 0x34,
		0x1a, 0x12, 0x34, 0x56, 0x78,
		0x1b, 0x12, 0x34, 0x56, 0x78, 0x9a, 0xbc, 0xde, 0xf0,
		0x3b, 0x12, 0x34, 0x56, 0x78, 0x9a, 0xbc, 0xde, 0xf0,
		0x1b, 0x01, 0x23, 0x45, 0x67, 0x89, 0xab, 0xcd, 0xef,
		0x3b, 0x01, 0x23, 0x45, 0x67, 0x89, 0xab, 0xcd, 0xee,
		END
	};

	struct Uint64List result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Uint64List(uint64_list_payload1,
		sizeof(uint64_list_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(uint64_list_payload1), num_decode, NULL);

	zassert_equal(5, result.uint64_count, NULL);
	zassert_equal(0x10, result.uint64[0], NULL);
	zassert_equal(0x20, result.uint64[1], NULL);
	zassert_equal(0x1234, result.uint64[2], NULL);
	zassert_equal(0x12345678, result.uint64[3], NULL);
	zassert_equal(0x123456789abcdef0, result.uint64[4], NULL);
}


ZTEST(cbor_decode_test5, test_type_limits)
{
	uint8_t type_limits_payload1[] = {LIST(7),
		0x18, 0xFF, 0x19, 0xFF, 0xFF, 0x18, 0xFF, 0x18, 0x7F, 0x38, 0x7F, 0x20,
		MAP(1), 0x18, 0xFF, 0x38, 0x7F, END
		END
	};
	uint8_t type_limits_payload2[] = {LIST(7),
		0x00, 0x00, 0x01, 0x38, 0x7F, 0x38, 0x7F, 0x38, 0x7F,
		MAP(1), 0x00, 0x18, 0x7F, END
		END
	};
	uint8_t type_limits_payload3_inv[] = {LIST(7), /* tl_uint8 = 256 */
		0x19, 0x01, 0x00, 0x00, 0x01, 0x00, 0x00, 0x20, MAP(1), 0x00, 0x00, END END
	};
	uint8_t type_limits_payload4_inv[] = {LIST(7), /* tl_uint8_min = 0 */
		0x00, 0x00, 0x00, 0x00, 0x00, 0x20, MAP(1), 0x00, 0x00, END END
	};
	uint8_t type_limits_payload5_inv[] = {LIST(7), /* tl_int8 = 128 */
		0x00, 0x00, 0x01, 0x18, 0x80, 0x00, 0x20, MAP(1), 0x00, 0x00, END END
	};
	uint8_t type_limits_payload6_inv[] = {LIST(7), /* tl_int8_max = 101 */
		0x00, 0x00, 0x01, 0x00, 0x18, 0x65, 0x20, MAP(1), 0x00, 0x00, END END
	};
	struct TypeLimits result;
	size_t num_decode;
	int ret;

	ret = cbor_decode_TypeLimits(type_limits_payload1,
		sizeof(type_limits_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(type_limits_payload1), num_decode);
	zassert_equal(UINT8_MAX, result.tl_uint8);
	zassert_equal(UINT16_MAX, result.tl_uint16);
	zassert_equal(UINT8_MAX, result.tl_uint8_min);
	zassert_equal(INT8_MAX, result.tl_int8);
	zassert_equal(INT8_MIN, result.tl_int8_max);
	zassert_equal(-1, result.tl_nint8);
	zassert_equal(UINT8_MAX, result.uintint_key);
	zassert_equal(INT8_MIN, result.uintint);

	ret = cbor_decode_TypeLimits(type_limits_payload2,
		sizeof(type_limits_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(type_limits_payload2), num_decode);
	zassert_equal(0, result.tl_uint8);
	zassert_equal(0, result.tl_uint16);
	zassert_equal(1, result.tl_uint8_min);
	zassert_equal(INT8_MIN, result.tl_int8);
	zassert_equal(INT8_MIN, result.tl_int8_max);
	zassert_equal(INT8_MIN, result.tl_nint8);
	zassert_equal(0, result.uintint_key);
	zassert_equal(INT8_MAX, result.uintint);

	ret = cbor_decode_TypeLimits(type_limits_payload3_inv,
		sizeof(type_limits_payload3_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_INT_SIZE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_TypeLimits(type_limits_payload4_inv,
		sizeof(type_limits_payload4_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_TypeLimits(type_limits_payload5_inv,
		sizeof(type_limits_payload5_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_INT_SIZE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_TypeLimits(type_limits_payload6_inv,
		sizeof(type_limits_payload6_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));
}


/* The encoding of a list element with a bound: a valid value at or just inside the bound, and
 * an invalid value just outside it (if the bound isn't the limit of the C type). */
struct bound_elem {
	uint8_t len;
	bool has_inv;
	uint8_t valid[9];
	uint8_t inv[9];
};


/* The elements of TypeLimitBounds. */
static const struct bound_elem type_limit_bounds_elems[] = {
	{1, true, {0x01}, {0x00}}, /* tlb_uint_gt0: 1, 0 */
	{1, true, {0x00}, {0x01}}, /* tlb_uint_le0: 0, 1 */
	{1, true, {0x00}, {0x01}}, /* tlb_uint_lt1: 0, 1 */
	{1, false, {0x00}}, /* tlb_uint_ge0: 0 */
	{2, true, {0x18, 0xFE}, {0x18, 0xFF}}, /* tlb_uint8_lt_max: 0xFE, 0xFF */
	{3, true, {0x19, 0xFF, 0xFE}, {0x19, 0xFF, 0xFF}}, /* tlb_uint16_lt_max */
	{5, true, {0x1A, 0xFF, 0xFF, 0xFF, 0xFE}, {0x1A, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_uint32_lt_max */
	{9, true, {0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFE},
		{0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_uint64_lt_max */
	{9, true, {0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF},
		{0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFE}}, /* tlb_uint64_ge_max */
	{9, false, {0x1B, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_uint64_le_max */
	{2, true, {0x18, 0x7E}, {0x18, 0x7F}}, /* tlb_int8_lt_max: 126, 127 */
	{3, true, {0x19, 0x7F, 0xFE}, {0x19, 0x7F, 0xFF}}, /* tlb_int16_lt_max */
	{5, true, {0x3A, 0x7F, 0xFF, 0xFF, 0xFE}, {0x3A, 0x7F, 0xFF, 0xFF, 0xFF}}, /* tlb_int32_gt_min */
	{5, true, {0x1A, 0x7F, 0xFF, 0xFF, 0xFE}, {0x1A, 0x7F, 0xFF, 0xFF, 0xFF}}, /* tlb_int32_lt_max */
	{9, true, {0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFE},
		{0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_int64_gt_min */
	{9, true, {0x1B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFE},
		{0x1B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_int64_lt_max */
	{9, false, {0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_int64_ge_min */
	{9, false, {0x1B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_int64_le_max */
	{9, true, {0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFE},
		{0x3B, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}}, /* tlb_nint64_gt_min */
};


/* Build the payload of a list of elems, with the invalid value for element number inv_idx. */
static size_t bounds_payload(uint8_t *payload, uint8_t list_start, const struct bound_elem *elems,
		size_t num_elems, size_t inv_idx)
{
	const uint8_t list_start_end[] = {LIST(0), END}; /* Only used for END. */
	size_t len = 0;

	payload[len++] = list_start;
	for (size_t i = 0; i < num_elems; i++) {
		memcpy(&payload[len], (i == inv_idx) ? elems[i].inv : elems[i].valid, elems[i].len);
		len += elems[i].len;
	}
	if (sizeof(list_start_end) > 1) {
		payload[len++] = list_start_end[sizeof(list_start_end) - 1];
	}
	return len;
}


ZTEST(cbor_decode_test5, test_type_limit_bounds)
{
	uint8_t payload[110];
	size_t payload_len;
	struct TypeLimitBounds result;
	size_t num_decode;
	int ret;

	payload_len = bounds_payload(payload, LIST2(3), type_limit_bounds_elems,
		ARRAY_SIZE(type_limit_bounds_elems), SIZE_MAX);
	ret = cbor_decode_TypeLimitBounds(payload, payload_len, &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(payload_len, num_decode);
	zassert_equal(1, result.tlb_uint_gt0);
	zassert_equal(0, result.tlb_uint_le0);
	zassert_equal(0, result.tlb_uint_lt1);
	zassert_equal(0, result.tlb_uint_ge0);
	zassert_equal(UINT8_MAX - 1, result.tlb_uint8_lt_max);
	zassert_equal(UINT16_MAX - 1, result.tlb_uint16_lt_max);
	zassert_equal(UINT32_MAX - 1, result.tlb_uint32_lt_max);
	zassert_equal(UINT64_MAX - 1, result.tlb_uint64_lt_max);
	zassert_equal(UINT64_MAX, result.tlb_uint64_ge_max);
	zassert_equal(UINT64_MAX, result.tlb_uint64_le_max);
	zassert_equal(INT8_MAX - 1, result.tlb_int8_lt_max);
	zassert_equal(INT16_MAX - 1, result.tlb_int16_lt_max);
	zassert_equal(INT32_MIN + 1, result.tlb_int32_gt_min);
	zassert_equal(INT32_MAX - 1, result.tlb_int32_lt_max);
	zassert_equal(INT64_MIN + 1, result.tlb_int64_gt_min);
	zassert_equal(INT64_MAX - 1, result.tlb_int64_lt_max);
	zassert_equal(INT64_MIN, result.tlb_int64_ge_min);
	zassert_equal(INT64_MAX, result.tlb_int64_le_max);
	zassert_equal(INT64_MIN + 1, result.tlb_nint64_gt_min);

	for (size_t i = 0; i < ARRAY_SIZE(type_limit_bounds_elems); i++) {
		if (!type_limit_bounds_elems[i].has_inv) {
			continue;
		}
		payload_len = bounds_payload(payload, LIST2(3), type_limit_bounds_elems,
			ARRAY_SIZE(type_limit_bounds_elems), i);
		ret = cbor_decode_TypeLimitBounds(payload, payload_len, &result, &num_decode);
		zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "elem %zu: %s\n", i, zcbor_error_str(ret));
	}
}


ZTEST(cbor_decode_test5, test_bstr_size)
{
	uint8_t bstr_size_payload1[] = {MAP(2),
		0x61, 's',
		0x4c, 0x00, 0x11, 0x22, 0x33, 0x44, 0x55,
		0x66, 0x77, 0x88, 0x99, 0xaa, 0xbb,
		0x61, 'c',
		0x50, 0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77,
		0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff,
		END
	};
	uint8_t bstr_size_payload2[] = {MAP(2),
		0x61, 's',
		0x4c, 0x00, 0x11, 0x22, 0x33, 0x44, 0x55,
		0x66, 0x77, 0x88, 0x99, 0xaa, 0xbb,
		0x61, 'c',
		0x40,
		END
	};
	uint8_t bstr_size_payload_inv3[] = {MAP(2),
		0x61, 's',
		0x4c, 0x00, 0x11, 0x22, 0x33, 0x44, 0x55,
		0x66, 0x77, 0x88, 0x99, 0xaa, 0xbb,
		0x61, 'c',
		0x41, 0x00,
		END
	};

	struct BstrSize result;
	size_t num_decode;

	int ret = cbor_decode_BstrSize(bstr_size_payload1,
		sizeof(bstr_size_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(bstr_size_payload1), num_decode, NULL);
	zassert_equal(12, result.bstr12_m.len, NULL);
	zassert_equal(BstrSize_check_bstr16_c, result.check_choice);
	zassert_equal(16, result.bstr16.len);

	ret = cbor_decode_BstrSize(bstr_size_payload2,
		sizeof(bstr_size_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(12, result.bstr12_m.len, NULL);
	zassert_equal(BstrSize_check_bstr0_c, result.check_choice);
	zassert_equal(0, result.bstr0.len);

	ret = cbor_decode_BstrSize(bstr_size_payload_inv3,
		sizeof(bstr_size_payload_inv3), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_RANGE, ret, "%s\n", zcbor_error_str(ret));
}


/** Regression test for a bug where some decoding functions were not called
 *  because of the union_int optimization */
ZTEST(cbor_decode_test5, test_map_union_prim_alias)
{
	uint8_t map_union_prim_alias_payload0[] = {MAP(1), 0, 0, END};
	uint8_t map_union_prim_alias_payload1[] = {MAP(1), 1, 1, END};
	uint8_t map_union_prim_alias_payload2[] = {MAP(1), 2, 0xf6, END};
	uint8_t map_union_prim_alias_payload3[] = {MAP(1), 3, 0xf6, END};
	uint8_t map_union_prim_alias_payload4[] = {MAP(1), 4, 0xf6, END};
	uint8_t map_union_prim_alias_payload5[] = {MAP(1), 5, 5, END};
	uint8_t map_union_prim_alias_payload6[] = {MAP(1), 6, 6, END};

	struct MapUnionPrimAlias result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload0,
		sizeof(map_union_prim_alias_payload0), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload0), num_decode, NULL);
	zassert_equal(union_uint0_c, result.Union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload1,
		sizeof(map_union_prim_alias_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload1), num_decode, NULL);
	zassert_equal(union_uint1int_c, result.Union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload2,
		sizeof(map_union_prim_alias_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload2), num_decode, NULL);
	zassert_equal(union_uint2nil_c, result.Union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload3,
		sizeof(map_union_prim_alias_payload3), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload3), num_decode, NULL);
	zassert_equal(union_m_nil_m_c, result.Union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload4,
		sizeof(map_union_prim_alias_payload4), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload4), num_decode, NULL);
	zassert_equal(union_mm_nil_m_c, result.Union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload5,
		sizeof(map_union_prim_alias_payload5), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload5), num_decode, NULL);
	zassert_equal(union_m_int_m_c, result.Union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapUnionPrimAlias(map_union_prim_alias_payload6,
		sizeof(map_union_prim_alias_payload6), &result, &num_decode), NULL);
	zassert_equal(sizeof(map_union_prim_alias_payload6), num_decode, NULL);
	zassert_equal(union_m_6_m_c, result.Union_choice);
}


ZTEST(cbor_decode_test5, test_empty_group)
{
	uint8_t empty_group_payload0[] = {LIST(3), 0, LIST(0), END MAP(0), END END};
	uint8_t empty_group_payload1_inv[] = {LIST(3), 0, LIST(1), 0, END MAP(0), END END};
	uint8_t empty_group_payload2_inv[] = {LIST(3), 0, LIST(0), END MAP(1), 0, 0, END END};

	struct EmptyContainer result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_EmptyContainer(empty_group_payload0,
		sizeof(empty_group_payload0), &result, &num_decode), NULL);
	zassert_equal(sizeof(empty_group_payload0), num_decode, NULL);
	zassert_equal(0, result.Int);

	int err = cbor_decode_EmptyContainer(empty_group_payload1_inv,
		sizeof(empty_group_payload1_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));
	err = cbor_decode_EmptyContainer(empty_group_payload2_inv,
		sizeof(empty_group_payload2_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, err, "%s\n", zcbor_error_str(err));
}


ZTEST(cbor_decode_test5, test_single_elem_list)
{
	uint8_t single_elem_list_payload1[] = {LIST(4),
		LIST(1), 0x61, 's', END
		LIST(1), LIST(1), 0, END END
		LIST(1), 0xf5, END
		MAP(1), 1, 0x41, 0x02, END
		END
	};

	struct SingleElemList result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_SingleElemList(single_elem_list_payload1,
		sizeof(single_elem_list_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(single_elem_list_payload1), num_decode, NULL);
	zassert_equal(1, result.tstr.len);
	zassert_equal('s', result.tstr.value[0]);
	zassert_equal(0, result.MyInt_m);
	zassert_equal(1, result.uint1bstr.len);
	zassert_equal(2, result.uint1bstr.value[0]);
}


ZTEST(cbor_decode_test5, test_nested_choices)
{
	uint8_t nested_choices_payload1[] = {0xf6};
	uint8_t nested_choices_payload2[] = {LIST(2),
			LIST(1), 0x65, 'h', 'e', 'l', 'l', 'o', END
			LIST(1), 0x65, 'w', 'o', 'r', 'l', 'd', END
		END
	};
	uint8_t nested_choices_payload3[] = {LIST(3),
			LIST(1), 0x65, 'h', 'e', 'l', 'l', 'o', END
			0xf6,
			LIST(1), 0x65, 'w', 'o', 'r', 'l', 'd', END
		END
	};
	uint8_t nested_choices_payload4[] = {LIST(2),
			LIST(1), LIST(1),
				LIST(3),
					LIST(1), 0x65, 'h', 'e', 'l', 'l', 'o', END
					0xf6,
					LIST(1), 0x65, 'w', 'o', 'r', 'l', 'd', END
				END
			END END
			0xf6,
		END
	};
	uint8_t nested_choices_payload5[] = {LIST(2),
			MAP(2),
				0, LIST(1), 0x65, 'h', 'e', 'l', 'l', 'o', END
				1, LIST(1), 0x65, 'w', 'o', 'r', 'l', 'd', END
			END
			0xf6,
		END
	};
	struct Choice1 result1;
	struct Choice2 result2;
	struct Choice3 result3;
	struct Choice4 result4;
	struct Choice5 result5;

	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice1(nested_choices_payload1,
		sizeof(nested_choices_payload1), &result1, &num_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice2(nested_choices_payload1,
		sizeof(nested_choices_payload1), &result2, &num_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice3(nested_choices_payload1,
		sizeof(nested_choices_payload1), &result3, &num_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice4(nested_choices_payload1,
		sizeof(nested_choices_payload1), &result4, &num_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice5(nested_choices_payload1,
		sizeof(nested_choices_payload1), &result5, &num_decode), NULL);
	zassert_equal(result1.Choice1_choice, Choice1_nil_c);
	zassert_equal(result2.Choice2_choice, Choice2_nil_c);
	zassert_equal(result3.Choice3_choice, Choice3_nil_c);
	zassert_equal(result4.Choice4_choice, Choice4_nil_c);
	zassert_equal(result5.Choice5_choice, Choice5_nil_c);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice1(nested_choices_payload2,
		sizeof(nested_choices_payload2), &result1, &num_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice2(nested_choices_payload2,
		sizeof(nested_choices_payload2), &result2, &num_decode), NULL);
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice3(nested_choices_payload2,
		sizeof(nested_choices_payload2), &result3, &num_decode), NULL);

	zassert_equal(result1.Choice1_choice, Choice1_tstr_l_l_c);
	zassert_equal(result2.Choice2_choice, Choice2_tstr_l_l_c);
	zassert_equal(result3.Choice3_choice, Choice3_union_l_c);

	zassert_equal(2, result1.tstr_count);
	zassert_equal(2, result2.tstr_count);
	zassert_equal(2, result3.Union_count);
	zassert_equal(result3.Union[0].Union_choice, union_tstr_l_tstr_c);
	zassert_equal(result3.Union[1].Union_choice, union_tstr_l_tstr_c);
	zassert_zcbor_string(&result1.tstr[0], "hello", 5);
	zassert_zcbor_string(&result2.tstr[0], "hello", 5);
	zassert_zcbor_string(&result3.Union[0].tstr, "hello", 5);
	zassert_zcbor_string(&result1.tstr[1], "world", 5);
	zassert_zcbor_string(&result2.tstr[1], "world", 5);
	zassert_zcbor_string(&result3.Union[1].tstr, "world", 5);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice3(nested_choices_payload3,
		sizeof(nested_choices_payload3), &result3, &num_decode), NULL);

	zassert_equal(result3.Choice3_choice, Choice3_union_l_c);

	zassert_equal(3, result3.Union_count);
	zassert_equal(result3.Union[0].Union_choice, union_tstr_l_tstr_c);
	zassert_equal(result3.Union[1].Union_choice, Choice3_union_l_union_nil_c);
	zassert_equal(result3.Union[2].Union_choice, union_tstr_l_tstr_c);
	zassert_zcbor_string(&result3.Union[0].tstr, "hello", 5);
	zassert_zcbor_string(&result3.Union[2].tstr, "world", 5);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice4(nested_choices_payload4,
		sizeof(nested_choices_payload4), &result4, &num_decode), NULL);

	zassert_equal(result4.Choice4_choice, Choice4_union_l_c);
	zassert_equal(2, result4.Union_count);
	zassert_equal(result4.Union_count, 2);
	zassert_equal(result4.Union[0].Union_choice, Choice3_m_l_l_Choice3_m_l_Choice3_m_c);

	zassert_equal(3, result4.Union[0].Choice3_m.Union_count);
	zassert_equal(result4.Union[0].Choice3_m.Choice3_choice, Choice3_union_l_c);
	zassert_equal(result4.Union[0].Choice3_m.Union[0].Union_choice, union_tstr_l_tstr_c);
	zassert_equal(result4.Union[0].Choice3_m.Union[1].Union_choice, Choice3_union_l_union_nil_c);
	zassert_equal(result4.Union[0].Choice3_m.Union[2].Union_choice, union_tstr_l_tstr_c);
	zassert_zcbor_string(&result4.Union[0].Choice3_m.Union[0].tstr, "hello", 5);
	zassert_zcbor_string(&result4.Union[0].Choice3_m.Union[2].tstr, "world", 5);

	zassert_equal(result4.Union[1].Union_choice, Choice4_union_l_union_nil_c);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Choice5(nested_choices_payload5,
		sizeof(nested_choices_payload5), &result5, &num_decode), NULL);

	zassert_equal(result5.Choice5_choice, Choice5_union_l_c);
	zassert_equal(2, result5.Union_count);
	zassert_equal(result5.Union[0].Union_choice, union_map_c);
	zassert_equal(result5.Union[0].tstr_l_count, 2);
	zassert_equal(result5.Union[0].tstr_l[0].tstr_l_key, 0);
	zassert_zcbor_string(&result5.Union[0].tstr_l[0].tstr, "hello", 5);
	zassert_equal(result5.Union[0].tstr_l[1].tstr_l_key, 1);
	zassert_zcbor_string(&result5.Union[0].tstr_l[1].tstr, "world", 5);
	zassert_equal(result5.Union[1].Union_choice, Choice5_union_l_union_nil_c);
}


ZTEST(cbor_decode_test5, test_optlist)
{
	uint8_t optlist_payload1[] = {LIST(1),
			10,
		END
	};
	uint8_t optlist_payload2[] = {LIST(2),
			11,
			LIST(1), 0x18, 100, END
		END
	};
	struct OptList result;

	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptList(optlist_payload1,
		sizeof(optlist_payload1), &result, &num_decode));

	zassert_false(result.uint_present);
	zassert_equal(10, result.optlist_int);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptList(optlist_payload2,
		sizeof(optlist_payload2), &result, &num_decode));

	zassert_true(result.uint_present);
	zassert_equal(11, result.optlist_int);
	zassert_equal(100, result.uint);
}


ZTEST(cbor_decode_test5, test_unicode_escape)
{
	uint8_t unicode_escape_payload1[] = {
		LIST(7),
			0x73, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
			0x73, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
			0x73, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
			0x73, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
			0x53, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
			0x53, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
			0x53, 'D', 'o', 'm', 'i', 'n', 'o', '\'', 's', ' ',
				0xf0, 0x9f, 0x81, 0xb3, ' ', '+', ' ', 0xe2, 0x8c, 0x98,
		END
	};

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnicodeEscape(unicode_escape_payload1,
		sizeof(unicode_escape_payload1), NULL, NULL));
}


/** This test checks that backups are handled properly when list decoding fails.
 *  E.g. in ambiglist_payload1, emptylist is missing, and the first list belongs
 *  in intlist, but the decoder cannot know that until it opens it and sees that
 *  it is not empty. */
ZTEST(cbor_decode_test5, test_ambiglist)
{

	uint8_t ambiglist_payload1[] = {LIST(2),
			LIST(1), 11, END
			LIST(2), 11, 0x60, END
		END
	};
	uint8_t ambiglist_payload2[] = {LIST(2),
			LIST(2), 11, 12, END
			LIST(3), 11, 0x60, 0x61, 'a', END
		END
	};
	uint8_t ambiglist_payload3[] = {LIST(1),
			LIST(3), 11, 0x60, 0x61, 'a', END
		END
	};
	uint8_t ambiglist_payload4[] = {LIST(2),
			LIST(0), END
			LIST(3), 11, 0x60, 0x61, 'a', END
		END
	};
	struct AmbigList result;

	size_t num_decode;

	int err = cbor_decode_AmbigList(ambiglist_payload1,
		sizeof(ambiglist_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));

	zassert_false(result.emptylist_present);
	zassert_equal(1, result.intlist_count);
	zassert_equal(1, result.tstr_count);

	err = cbor_decode_AmbigList(ambiglist_payload2,
		sizeof(ambiglist_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));

	zassert_false(result.emptylist_present);
	zassert_equal(1, result.intlist_count);
	zassert_equal(2, result.tstr_count);

	err = cbor_decode_AmbigList(ambiglist_payload3,
		sizeof(ambiglist_payload3), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));

	zassert_false(result.emptylist_present);
	zassert_equal(0, result.intlist_count);
	zassert_equal(2, result.tstr_count);

	err = cbor_decode_AmbigList(ambiglist_payload4,
		sizeof(ambiglist_payload4), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));

	zassert_true(result.emptylist_present);
	zassert_equal(0, result.intlist_count);
	zassert_equal(2, result.tstr_count);
}


ZTEST(cbor_decode_test5, test_union_default)
{
	uint8_t union_default_payload1[] = {LIST(1), 1, END};
	uint8_t union_default_payload2[] = {LIST(2), 2, 1, END};
	uint8_t union_default_payload3[] = {LIST(3), 3, 2, 0xF6, END};
	uint8_t union_default_payload4[] = {LIST(2), 4, LIST(1), 5, END END};
	uint8_t union_default_payload5_inv[] = {LIST(2), 4, 4, END};
	uint8_t union_default_payload6[] = {LIST(2), 4, LIST(1), 0x40, END END};

	struct UnionDefault result;
	size_t num_decode;

	/* Before each decode, set every checked choice that could already hold the expected value
	 * (from uninitialized memory or from the previous decode) to another value, so the check
	 * fails if the decoder doesn't assign the choice. */
	result.foo.foo_choice = UnionDefault_foo_FooA_c;
	result.bar.bar_choice = bar_BarA_c;
	result.baz.baz_choice = UnionDefault_baz_BazB_c;
	result.qux.qux_choice = UnionDefault_qux_QuxX_c;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionDefault(union_default_payload1,
		sizeof(union_default_payload1), &result, &num_decode));
	zassert_equal(1, result.Int, NULL);
	zassert_equal(UnionDefault_foo_FooC_c, result.foo.foo_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(UnionDefault_bar_noBar_c, result.bar.bar_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(baz_BazA_c, result.baz.baz_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(UnionDefault_qux_QuxNl_c, result.qux.qux_choice, NULL); /* Not present, default value is reported. */


	result.bar.bar_choice = bar_BarA_c;
	result.baz.baz_choice = UnionDefault_baz_BazB_c;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionDefault(union_default_payload2,
		sizeof(union_default_payload2), &result, &num_decode));
	zassert_equal(2, result.Int, NULL);
	zassert_equal(UnionDefault_foo_FooA_c, result.foo.foo_choice, NULL);
	zassert_equal(UnionDefault_bar_noBar_c, result.bar.bar_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(baz_BazA_c, result.baz.baz_choice, NULL); /* Not present, default value is reported. */

	result.bar.bar_choice = bar_BarA_c;
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionDefault(union_default_payload3,
		sizeof(union_default_payload3), &result, &num_decode));
	zassert_equal(3, result.Int, NULL);
	zassert_equal(UnionDefault_foo_FooB_c, result.foo.foo_choice, NULL);
	zassert_equal(UnionDefault_bar_noBar_c, result.bar.bar_choice, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_UnionDefault(union_default_payload4,
		sizeof(union_default_payload4), &result, &num_decode));
	zassert_equal(4, result.Int, NULL);
	zassert_equal(UnionDefault_foo_FooC_c, result.foo.foo_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(bar_BarA_c, result.bar.bar_choice, NULL);
	zassert_equal(1, result.bar.Int_count, NULL);
	zassert_equal(5, result.bar.Int[0], NULL);

	int ret = cbor_decode_UnionDefault(union_default_payload5_inv,
		sizeof(union_default_payload5_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, ret, "%s\n", zcbor_error_str(ret));

	result.foo.foo_choice = UnionDefault_foo_FooA_c;
	result.bar.bar_choice = bar_BarA_c;
	result.baz.BazB_choice = BazB_BazC_c;
	ret = cbor_decode_UnionDefault(union_default_payload6,
		sizeof(union_default_payload6), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(UnionDefault_foo_FooC_c, result.foo.foo_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(UnionDefault_bar_noBar_c, result.bar.bar_choice, NULL); /* Not present, default value is reported. */
	zassert_equal(UnionDefault_baz_BazB_c, result.baz.baz_choice, NULL);
	zassert_equal(BazB_bstr_l_c, result.baz.BazB_choice, NULL);
}


/** This test checks that decoding an empty list/map from data with elements fails without
 *  leaving the state behind, so that decoding can continue with the next alternative/element.
 *  In empty_first_payload1, each of the empty lists/maps in EmptyFirst is tried on a list/map
 *  with elements. In empty_first_payload2, the empty lists/maps are present. */
ZTEST(cbor_decode_test5, test_empty_first)
{
	uint8_t empty_first_payload1[] = {LIST(9),
		LIST(2), 1, 2, END
		MAP(1), 3, 4, END
		LIST(1), 0x61, 'a', END
		MAP(1), 0x61, 'b', 5, END
		LIST(0), END
		LIST(0), END
		LIST(1), 0xF5, END
		MAP(0), END
		MAP(1), 0xF4, 6, END
		END
	};
	uint8_t empty_first_payload2[] = {LIST(8),
		LIST(0), END
		MAP(0), END
		LIST(0), END
		LIST(1), 0x61, 'a', END
		MAP(0), END
		MAP(1), 0x61, 'b', 5, END
		LIST(1), 0xF5, END
		MAP(1), 0xF4, 6, END
		END
	};
	struct EmptyFirst result;
	size_t num_decode;

	int err = cbor_decode_EmptyFirst(empty_first_payload1,
		sizeof(empty_first_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(empty_first_payload1), num_decode, NULL);

	zassert_equal(ef_union_list_EFIntList_c, result.ef_union_list_choice, NULL);
	zassert_equal(2, result.Int_count, NULL);
	zassert_equal(1, result.Int[0], NULL);
	zassert_equal(2, result.Int[1], NULL);
	zassert_equal(ef_union_map_EFIntMap_c, result.ef_union_map_choice, NULL);
	zassert_equal(1, result.intint_count, NULL);
	zassert_equal(3, result.intint[0].intint_key, NULL);
	zassert_equal(4, result.intint[0].intint, NULL);
	zassert_false(result.ef_opt_list_present, NULL);
	zassert_equal(1, result.tstr_count, NULL);
	zassert_false(result.ef_opt_map_present, NULL);
	zassert_equal(1, result.tstrint_count, NULL);
	zassert_equal(5, result.tstrint[0].tstrint, NULL);
	zassert_equal(2, result.ef_rep_list_count, NULL);
	zassert_equal(1, result.Bool_count, NULL);
	zassert_true(result.Bool[0], NULL);
	zassert_equal(1, result.ef_rep_map_count, NULL);
	zassert_equal(1, result.boolint_count, NULL);
	zassert_false(result.boolint[0].boolint_key, NULL);
	zassert_equal(6, result.boolint[0].boolint, NULL);

	err = cbor_decode_EmptyFirst(empty_first_payload2,
		sizeof(empty_first_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(empty_first_payload2), num_decode, NULL);

	zassert_equal(ef_union_list_EFEmptyList_c, result.ef_union_list_choice, NULL);
	zassert_equal(ef_union_map_EFEmptyMap_c, result.ef_union_map_choice, NULL);
	zassert_true(result.ef_opt_list_present, NULL);
	zassert_equal(1, result.tstr_count, NULL);
	zassert_true(result.ef_opt_map_present, NULL);
	zassert_equal(1, result.tstrint_count, NULL);
	zassert_equal(0, result.ef_rep_list_count, NULL);
	zassert_equal(1, result.Bool_count, NULL);
	zassert_equal(0, result.ef_rep_map_count, NULL);
	zassert_equal(1, result.boolint_count, NULL);
}


ZTEST(cbor_decode_test5, test_opt_union)
{
	uint8_t opt_union_payload1[] = {LIST(0), END};
	uint8_t opt_union_payload2[] = {LIST(1), 1, END};
	struct OptUnion result;
	size_t num_decode;


	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptUnion(opt_union_payload1,
		sizeof(opt_union_payload1), &result, &num_decode));
	zassert_equal(false, result.foo_present, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptUnion(opt_union_payload2,
		sizeof(opt_union_payload2), &result, &num_decode));
	zassert_equal(true, result.foo_present, NULL);
	zassert_equal(OptUnion_foo_FooA_c, result.foo.foo_choice, NULL);
}


ZTEST(cbor_decode_test5, test_count_union)
{
	uint8_t count_union_payload1[] = {0xf6};
	uint8_t count_union_payload2[] = {1, 1};

	struct CountUnion result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_CountUnion(count_union_payload1,
		sizeof(count_union_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(count_union_payload1), num_decode, NULL);
	zassert_equal(CountUnion_nil_c, result.CountUnion_choice, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_CountUnion(count_union_payload2,
		sizeof(count_union_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(count_union_payload2), num_decode, NULL);
	zassert_equal(CountUnion_uint1_c, result.CountUnion_choice, NULL);
	zassert_equal(2, result.uint1_count, NULL);
}


ZTEST(cbor_decode_test5, test_tags)
{
	uint8_t tags_payload1[] = {LIST(2),
		0xD9, 0x04, 0xd2, 0x01, /* #6.1234(1) */
		0xD9, 0x0d, 0x80, 0xf5, /* #6.3456(true) */
		END
	};
	uint8_t tags_payload2[] = {LIST(2),
		0xD9, 0x09, 0x29, 0x10, /* #6.2345(16) */
		0xD9, 0x0d, 0x80, 0xf4, /* #6.3456(false) */
		END
	};
	uint8_t tags_payload3[] = {LIST(3),
		0xD9, 0x04, 0xd2, 0x01, /* #6.1234(1) */
		0xD9, 0x0d, 0x80, 0xf5, /* #6.3456(true) */
		0xD9, 0x04, 0xd2, 0x18, 0x63, /* #6.1234(99) */
		END
	};
	uint8_t tags_payload4[] = {LIST(3),
		0xD9, 0x09, 0x29, 0x24, /* #6.2345(-5) */
		0xD9, 0x0d, 0x80, 0xf4, /* #6.3456(false) */
		0xD9, 0x04, 0xd2, 0x07, /* #6.1234(7) */
		END
	};
	uint8_t tags_payload5_inv[] = {LIST(2),
		0xD9, 0x04, 0xd3, 0x01, /* #6.1235(1) - here */
		0xD9, 0x0d, 0x80, 0xf5, /* #6.3456(true) */
		END
	};

	struct Tags result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Tags(tags_payload1,
		sizeof(tags_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(tags_payload1), num_decode, NULL);
	zassert_equal(Tags_tag1_tag1_alt1_c, result.tag1_choice, NULL);
	zassert_equal(1, result.tag1_alt1, NULL);
	zassert_equal(Tags_tag2_tag2_alt2_c, result.tag2_choice, NULL);
	zassert_equal(true, result.tag2_alt2, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Tags(tags_payload2,
		sizeof(tags_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(tags_payload2), num_decode, NULL);
	zassert_equal(Tags_tag1_tag1_alt2_c, result.tag1_choice, NULL);
	zassert_equal(16, result.tag1_alt2, NULL);
	zassert_equal(Tags_tag2_tag2_alt2_c, result.tag2_choice, NULL);
	zassert_equal(false, result.tag2_alt2, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Tags(tags_payload3,
		sizeof(tags_payload3), &result, &num_decode), NULL);
	zassert_equal(sizeof(tags_payload3), num_decode, NULL);
	zassert_equal(Tags_tag1_tag1_alt1_c, result.tag1_choice, NULL);
	zassert_equal(1, result.tag1_alt1, NULL);
	zassert_equal(tag2_t3456bool_l_c, result.tag2_choice, NULL);
	zassert_equal(true, result.t3456bool, NULL);
	zassert_equal(99, result.t1234int, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_Tags(tags_payload4,
		sizeof(tags_payload4), &result, &num_decode), NULL);
	zassert_equal(sizeof(tags_payload4), num_decode, NULL);
	zassert_equal(Tags_tag1_tag1_alt2_c, result.tag1_choice, NULL);
	zassert_equal(-5, result.tag1_alt2, NULL);
	zassert_equal(tag2_t3456bool_l_c, result.tag2_choice, NULL);
	zassert_equal(false, result.t3456bool, NULL);
	zassert_equal(7, result.t1234int, NULL);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_Tags(tags_payload5_inv,
		sizeof(tags_payload5_inv), &result, &num_decode), NULL);
}


ZTEST(cbor_decode_test5, test_quant_tags)
{
	/* Tags: 23: 0xD7, 24: 0xD8 0x18, 255: 0xD8 0xFF, 256: 0xD9 0x01 0x00,
	 * 65535: 0xD9 0xFF 0xFF, 65536: 0xDA 0x00 0x01 0x00 0x00,
	 * 4294967295: 0xDA 0xFF 0xFF 0xFF 0xFF, 305419896: 0xDA 0x12 0x34 0x56 0x78 */
	uint8_t quant_tags_payload1[] = {LIST(4),
		0xD8, 0xFF, 0x40, /* #6.255(h'') */
		0xD9, 0x01, 0x00, 0xF5, /* #6.256(true) */
		0xD9, 0x01, 0x00, 0xF4, /* #6.256(false) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload2[] = {LIST(D),
		0xD7, 0x05, /* #6.23(5) */
		0xD8, 0x18, 0x61, 'a', /* #6.24("a") */
		0xD8, 0x18, 0x62, 'b', 'c', /* #6.24("bc") */
		0xD8, 0xFF, 0x41, 0x01, /* #6.255(h'01') */
		0xD8, 0xFF, 0x40, /* #6.255(h'') */
		0xD9, 0x01, 0x00, 0xF5, /* #6.256(true) */
		0xD9, 0x01, 0x00, 0xF4, /* #6.256(false) */
		0xD9, 0x01, 0x00, 0xF5, /* #6.256(true) */
		0xD9, 0xFF, 0xFF, 0xFB, 0x3F, 0xF8, 0, 0, 0, 0, 0, 0, /* #6.65535(1.5) */
		0xDA, 0x00, 0x01, 0x00, 0x00, 0xF6, /* #6.65536(nil) */
		0xDA, 0xFF, 0xFF, 0xFF, 0xFF, 0x05, /* #6.4294967295(5) */
		0xDA, 0xFF, 0xFF, 0xFF, 0xFF, 0x05, /* #6.4294967295(5) */
		MAP(1), 0x01, 0xDA, 0x12, 0x34, 0x56, 0x78, 0x07, END /* {1: #6.305419896(7)} */
		END
	};

	/* Tags encoded with a longer argument than needed. Valid unless canonical. */
	uint8_t quant_tags_payload3_noncanon[] = {LIST(5),
		0xD8, 0x17, 0x05, /* #6.23(5) with a 1-byte argument */
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload4_noncanon[] = {LIST(4),
		0xD9, 0x00, 0xFF, 0x40, /* #6.255(h'') with a 2-byte argument */
		0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload5_noncanon[] = {LIST(4),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5,
		0xDA, 0x00, 0x00, 0x01, 0x00, 0xF4, /* #6.256(false) with a 4-byte argument */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload6_noncanon[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xDA, 0x00, 0x00, 0xFF, 0xFF, /* #6.65535(1.5) with a 4-byte argument */
		0xFB, 0x3F, 0xF8, 0, 0, 0, 0, 0, 0,
		MAP(0), END
		END
	};

	uint8_t quant_tags_payload7_inv[] = {LIST(9), /* No tags */
		0x05, 0x61, 'a', 0x40, 0xF5, 0xF4,
		0xFB, 0x3F, 0xF8, 0, 0, 0, 0, 0, 0,
		0xF6, 0x05, MAP(1), 0x01, 0x07, END
		END
	};

	/* Missing tags */
	uint8_t quant_tags_payload8_inv[] = {LIST(5),
		0x05, /* 5 (missing #6.23) */
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload9_inv[] = {LIST(5),
		0x61, 'a', /* "a" (missing #6.24) */
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload10_inv[] = {LIST(4),
		0x40, /* h'' (missing #6.255) */
		0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload11_inv[] = {LIST(4),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5,
		0xF4, /* false (missing #6.256) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload12_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xFB, 0x3F, 0xF8, 0, 0, 0, 0, 0, 0, /* 1.5 (missing #6.65535) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload13_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xF6, /* nil (missing #6.65536) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload14_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0x05, /* 5 (missing #6.4294967295) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload15_inv[] = {LIST(4),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		MAP(1), 0x01, 0x07, END /* {1: 7} (missing #6.305419896) */
		END
	};

	/* Wrong tags (off by one) */
	uint8_t quant_tags_payload16_inv[] = {LIST(5),
		0xD6, 0x05, /* #6.22(5) */
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload17_inv[] = {LIST(5),
		0xD8, 0x19, 0x61, 'a', /* #6.25("a") */
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload18_inv[] = {LIST(4),
		0xD8, 0xFE, 0x40, /* #6.254(h'') */
		0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4, MAP(0), END
		END
	};
	uint8_t quant_tags_payload19_inv[] = {LIST(4),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5,
		0xD9, 0x01, 0x01, 0xF4, /* #6.257(false) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload20_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xD9, 0xFF, 0xFE, 0xFB, 0x3F, 0xF8, 0, 0, 0, 0, 0, 0, /* #6.65534(1.5) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload21_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xDA, 0x00, 0x01, 0x00, 0x01, 0xF6, /* #6.65537(nil) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload22_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xDA, 0xFF, 0xFF, 0xFF, 0xFE, 0x05, /* #6.4294967294(5) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload23_inv[] = {LIST(4),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		MAP(1), 0x01, 0xDA, 0x12, 0x34, 0x56, 0x79, 0x07, END /* {1: #6.305419897(7)} */
		END
	};

	/* Other invalid payloads */
	uint8_t quant_tags_payload24_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		0xDA, 0xFF, 0xFF, 0xFF, 0xFF, 0x06, /* #6.4294967295(6) (wrong value) */
		MAP(0), END
		END
	};
	uint8_t quant_tags_payload25_inv[] = {LIST(5),
		0xD8, 0xFF, 0x40, 0xD9, 0x01, 0x00, 0xF5, 0xD9, 0x01, 0x00, 0xF4,
		/* #6.65536(nil) with an 8-byte argument, which zcbor_tag_decode() doesn't support. */
		0xDB, 0, 0, 0, 0, 0x00, 0x01, 0x00, 0x00, 0xF6,
		MAP(0), END
		END
	};

	struct QuantTags result;
	size_t num_decode;
	int ret;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantTags(quant_tags_payload1,
		sizeof(quant_tags_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(quant_tags_payload1), num_decode, NULL);
	zassert_false(result.qt_uint_present, NULL);
	zassert_equal(0, result.qt_tstr_count, NULL);
	zassert_equal(1, result.qt_bstr_count, NULL);
	zassert_equal(0, result.qt_bstr[0].len, NULL);
	zassert_equal(2, result.qt_bool_count, NULL);
	zassert_true(result.qt_bool[0], NULL);
	zassert_false(result.qt_bool[1], NULL);
	zassert_false(result.qt_float_present, NULL);
	zassert_false(result.qt_nil_present, NULL);
	zassert_equal(0, result.qt_five_count, NULL);
	zassert_false(result.qt_map_val_present, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantTags(quant_tags_payload2,
		sizeof(quant_tags_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(quant_tags_payload2), num_decode, NULL);
	zassert_true(result.qt_uint_present, NULL);
	zassert_equal(5, result.qt_uint, NULL);
	zassert_equal(2, result.qt_tstr_count, NULL);
	zassert_equal(1, result.qt_tstr[0].len, NULL);
	zassert_mem_equal("a", result.qt_tstr[0].value, 1, NULL);
	zassert_equal(2, result.qt_tstr[1].len, NULL);
	zassert_mem_equal("bc", result.qt_tstr[1].value, 2, NULL);
	zassert_equal(2, result.qt_bstr_count, NULL);
	zassert_equal(1, result.qt_bstr[0].len, NULL);
	zassert_equal(1, result.qt_bstr[0].value[0], NULL);
	zassert_equal(0, result.qt_bstr[1].len, NULL);
	zassert_equal(3, result.qt_bool_count, NULL);
	zassert_true(result.qt_bool[0], NULL);
	zassert_false(result.qt_bool[1], NULL);
	zassert_true(result.qt_bool[2], NULL);
	zassert_true(result.qt_float_present, NULL);
	zassert_equal(1.5, result.qt_float, NULL);
	zassert_true(result.qt_nil_present, NULL);
	zassert_equal(2, result.qt_five_count, NULL);
	zassert_true(result.qt_map_val_present, NULL);
	zassert_equal(7, result.qt_map_val, NULL);

#ifdef ZCBOR_CANONICAL
	ret = cbor_decode_QuantTags(quant_tags_payload3_noncanon,
		sizeof(quant_tags_payload3_noncanon), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_ITERATIONS, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_QuantTags(quant_tags_payload4_noncanon,
		sizeof(quant_tags_payload4_noncanon), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_ITERATIONS, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_QuantTags(quant_tags_payload5_noncanon,
		sizeof(quant_tags_payload5_noncanon), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_ITERATIONS, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_QuantTags(quant_tags_payload6_noncanon,
		sizeof(quant_tags_payload6_noncanon), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
#else
	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantTags(quant_tags_payload3_noncanon,
		sizeof(quant_tags_payload3_noncanon), &result, &num_decode), NULL);
	zassert_equal(sizeof(quant_tags_payload3_noncanon), num_decode, NULL);
	zassert_true(result.qt_uint_present, NULL);
	zassert_equal(5, result.qt_uint, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantTags(quant_tags_payload4_noncanon,
		sizeof(quant_tags_payload4_noncanon), &result, &num_decode), NULL);
	zassert_equal(sizeof(quant_tags_payload4_noncanon), num_decode, NULL);
	zassert_equal(1, result.qt_bstr_count, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantTags(quant_tags_payload5_noncanon,
		sizeof(quant_tags_payload5_noncanon), &result, &num_decode), NULL);
	zassert_equal(sizeof(quant_tags_payload5_noncanon), num_decode, NULL);
	zassert_equal(2, result.qt_bool_count, NULL);
	zassert_false(result.qt_bool[1], NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_QuantTags(quant_tags_payload6_noncanon,
		sizeof(quant_tags_payload6_noncanon), &result, &num_decode), NULL);
	zassert_equal(sizeof(quant_tags_payload6_noncanon), num_decode, NULL);
	zassert_true(result.qt_float_present, NULL);
	zassert_equal(1.5, result.qt_float, NULL);
#endif

	struct {
		uint8_t *payload;
		size_t len;
		int err;
	} invalid[] = {
		{quant_tags_payload7_inv, sizeof(quant_tags_payload7_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload8_inv, sizeof(quant_tags_payload8_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload9_inv, sizeof(quant_tags_payload9_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload10_inv, sizeof(quant_tags_payload10_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload11_inv, sizeof(quant_tags_payload11_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload12_inv, sizeof(quant_tags_payload12_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload13_inv, sizeof(quant_tags_payload13_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload14_inv, sizeof(quant_tags_payload14_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload15_inv, sizeof(quant_tags_payload15_inv), ARR_ERR1},
		{quant_tags_payload16_inv, sizeof(quant_tags_payload16_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload17_inv, sizeof(quant_tags_payload17_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload18_inv, sizeof(quant_tags_payload18_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload19_inv, sizeof(quant_tags_payload19_inv), ZCBOR_ERR_ITERATIONS},
		{quant_tags_payload20_inv, sizeof(quant_tags_payload20_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload21_inv, sizeof(quant_tags_payload21_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload22_inv, sizeof(quant_tags_payload22_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload23_inv, sizeof(quant_tags_payload23_inv), ARR_ERR1},
		{quant_tags_payload24_inv, sizeof(quant_tags_payload24_inv), ZCBOR_ERR_WRONG_TYPE},
		{quant_tags_payload25_inv, sizeof(quant_tags_payload25_inv), ZCBOR_ERR_WRONG_TYPE},
	};

	for (size_t i = 0; i < ARRAY_SIZE(invalid); i++) {
		ret = cbor_decode_QuantTags(invalid[i].payload, invalid[i].len,
			&result, &num_decode);
		zassert_equal(invalid[i].err, ret, "payload%zu_inv: %s != %s\n", i + 7,
			zcbor_error_str(ret), zcbor_error_str(invalid[i].err));
	}
}


ZTEST(cbor_decode_test5, test_tagged_int_union)
{
	uint8_t tagged_int_union_payload1[] = {0xC5, 0x01}; /* #6.5(1) */
	uint8_t tagged_int_union_payload2[] = {0xC6, 0x02}; /* #6.6(2) */
	uint8_t tagged_int_union_payload3_inv[] = {0xC7, 0x01}; /* #6.7(1) */
	uint8_t tagged_int_union_payload4_inv[] = {0x01}; /* 1 */

	struct TaggedIntUnion result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_TaggedIntUnion(tagged_int_union_payload1,
		sizeof(tagged_int_union_payload1), &result, &num_decode), NULL);
	zassert_equal(sizeof(tagged_int_union_payload1), num_decode, NULL);
	zassert_equal(TaggedIntUnion_tagged_one_c, result.TaggedIntUnion_choice, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_TaggedIntUnion(tagged_int_union_payload2,
		sizeof(tagged_int_union_payload2), &result, &num_decode), NULL);
	zassert_equal(sizeof(tagged_int_union_payload2), num_decode, NULL);
	zassert_equal(TaggedIntUnion_tagged_two_c, result.TaggedIntUnion_choice, NULL);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_TaggedIntUnion(tagged_int_union_payload3_inv,
		sizeof(tagged_int_union_payload3_inv), &result, &num_decode), NULL);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, cbor_decode_TaggedIntUnion(tagged_int_union_payload4_inv,
		sizeof(tagged_int_union_payload4_inv), &result, &num_decode), NULL);
}


/* A union member that fails after its tag has been decoded must not leave the tag consumed. */
ZTEST(cbor_decode_test5, test_tagged_member_union)
{
	uint8_t tagged_member_union_payload1[] = {LIST(4),
		0xCB, 0x05, 0xCC, 0x06, 0xCD, 0x07, 0xCF, 0x08, END
	};
	uint8_t tagged_member_union_payload2[] = {LIST(3), 0xF5, 0x61, 'a', 0xCE, 0xF4, END};
	uint8_t tagged_member_union_payload3[] = {LIST(4), 0xF4, 0xF5, 0xCD, 0x01, 0xF5, END};
	/* #6.11(true) */
	uint8_t tagged_member_union_payload4_inv[] = {LIST(3), 0xCB, 0xF5, 0x61, 'a', 0xCD, 0x01, END};
	/* #6.12(true) */
	uint8_t tagged_member_union_payload5_inv[] = {LIST(3), 0xF5, 0xCC, 0xF5, 0xCD, 0x01, END};
	/* #6.13(#6.14(true)) */
	uint8_t tagged_member_union_payload6_inv[] = {LIST(3), 0xF5, 0x61, 'a', 0xCD, 0xCE, 0xF5, END};
	/* #6.15(true) */
	uint8_t tagged_member_union_payload7_inv[] = {LIST(4),
		0xF5, 0x61, 'a', 0xCD, 0x01, 0xCF, 0xF5, END
	};
	struct TaggedMemberUnion result;
	size_t num_decode;
	int ret;

	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload1,
		sizeof(tagged_member_union_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(tagged_member_union_payload1), num_decode);
	zassert_equal(TaggedMemberUnion_tmu1_tmu1_tagged_c, result.tmu1_choice);
	zassert_equal(5, result.tmu1_tagged);
	zassert_equal(TaggedMemberUnion_tmu2_union_c, result.tmu2_choice);
	zassert_equal(TaggedMemberUnion_tmu2_union_tmu2_tagged_c, result.Union_choice);
	zassert_equal(6, result.tmu2_tagged);
	zassert_equal(TaggedMemberUnion_tmu3_tmu3_tagged_c, result.tmu3_choice);
	zassert_equal(7, result.tmu3_tagged);
	zassert_true(result.tmu4_present);
	zassert_equal(TaggedMemberUnion_tmu4_tmu4_tagged_c, result.tmu4.tmu4_choice);
	zassert_equal(8, result.tmu4.tmu4_tagged);

	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload2,
		sizeof(tagged_member_union_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(tagged_member_union_payload2), num_decode);
	zassert_equal(TaggedMemberUnion_tmu1_tmu1_bool_c, result.tmu1_choice);
	zassert_true(result.tmu1_bool);
	zassert_equal(TaggedMemberUnion_tmu2_union_c, result.tmu2_choice);
	zassert_equal(TaggedMemberUnion_tmu2_union_tmu2_tstr_c, result.Union_choice);
	zassert_equal(1, result.tmu2_tstr.len);
	zassert_equal(TaggedMemberUnion_tmu3_tmu3_tagged_bool_c, result.tmu3_choice);
	zassert_false(result.tmu3_tagged_bool);
	zassert_false(result.tmu4_present);

	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload3,
		sizeof(tagged_member_union_payload3), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(tagged_member_union_payload3), num_decode);
	zassert_equal(TaggedMemberUnion_tmu1_tmu1_bool_c, result.tmu1_choice);
	zassert_false(result.tmu1_bool);
	zassert_equal(TaggedMemberUnion_tmu2_tmu2_bool_c, result.tmu2_choice);
	zassert_true(result.tmu2_bool);
	zassert_equal(TaggedMemberUnion_tmu3_tmu3_tagged_c, result.tmu3_choice);
	zassert_equal(1, result.tmu3_tagged);
	zassert_true(result.tmu4_present);
	zassert_equal(TaggedMemberUnion_tmu4_tmu4_bool_c, result.tmu4.tmu4_choice);
	zassert_true(result.tmu4.tmu4_bool);

	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload4_inv,
		sizeof(tagged_member_union_payload4_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload5_inv,
		sizeof(tagged_member_union_payload5_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload6_inv,
		sizeof(tagged_member_union_payload6_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_TaggedMemberUnion(tagged_member_union_payload7_inv,
		sizeof(tagged_member_union_payload7_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, ret, "%s\n", zcbor_error_str(ret));
}


/* Union members and optional elements that only fail without consuming anything, so they need no
 * restore. The tagged members' tags must still not be left consumed. */
ZTEST(cbor_decode_test5, test_safe_member_union)
{
	uint8_t safe_member_union_payload1[] = {LIST(8),
		0xD1, 0x01, 0xD0, 0x02, 0x42, 0x18, 0x34, 0x03, 0x04, 0xD0, 0x05, 0x06, 0x07, END
	};
	uint8_t safe_member_union_payload2[] = {LIST(5), 0xF5, 0xF4, 0x61, 'c', 0x61, 'd', 0xF4, END};
	uint8_t safe_member_union_payload3[] = {LIST(5),
		0x61, 'a', 0x61, 'b', 0x42, 0x18, 0x34, 0x01, 0x05, END
	};
	/* #6.17("a") */
	uint8_t safe_member_union_payload4_inv[] = {LIST(4),
		0xD1, 0x61, 'a', 0xF5, 0x61, 'c', 0x61, 'd', END
	};
	/* #6.16("b") */
	uint8_t safe_member_union_payload5_inv[] = {LIST(4),
		0xF5, 0xD0, 0x61, 'b', 0x61, 'c', 0x61, 'd', END
	};
	/* #6.16(true) */
	uint8_t safe_member_union_payload6_inv[] = {LIST(5),
		0xF5, 0xF5, 0x61, 'c', 0x61, 'd', 0xD0, 0xF5, END
	};
	struct SafeMemberUnion result;
	size_t num_decode;
	int ret;

	ret = cbor_decode_SafeMemberUnion(safe_member_union_payload1,
		sizeof(safe_member_union_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(safe_member_union_payload1), num_decode);
	zassert_equal(SafeMemberUnion_smu1_union_c, result.smu1_choice);
	zassert_equal(SafeMemberUnion_smu1_union_t17uint_c, result.Union_choice);
	zassert_equal(1, result.t17uint);
	zassert_equal(SafeMemberUnion_smu2_smu2_ref_c, result.smu2_choice);
	zassert_equal(TaggedUintBool_t16uint_c, result.smu2_ref.TaggedUintBool_choice);
	zassert_equal(2, result.smu2_ref.t16uint);
	zassert_equal(SafeMemberUnion_smu3_smu3_cbor_c, result.smu3_choice);
	zassert_equal(2, result.smu3_cbor.len);
	zassert_equal(SafeMemberUnion_smu4_smu4_uint_c, result.smu4_choice);
	zassert_equal(2, result.smu4_uint_count);
	zassert_equal(3, result.smu4_uint[0]);
	zassert_equal(4, result.smu4_uint[1]);
	zassert_true(result.smu5_present);
	zassert_equal(TaggedUintBool_t16uint_c, result.smu5.TaggedUintBool_choice);
	zassert_equal(5, result.smu5.t16uint);
	zassert_true(result.smu6_present);
	zassert_equal(2, result.smu6.SmuUints_count);
	zassert_equal(6, result.smu6.SmuUints[0]);
	zassert_equal(7, result.smu6.SmuUints[1]);

	ret = cbor_decode_SafeMemberUnion(safe_member_union_payload2,
		sizeof(safe_member_union_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(safe_member_union_payload2), num_decode);
	zassert_equal(SafeMemberUnion_smu1_union_c, result.smu1_choice);
	zassert_equal(SafeMemberUnion_smu1_union_bool_c, result.Union_choice);
	zassert_true(result.Bool);
	zassert_equal(SafeMemberUnion_smu2_smu2_ref_c, result.smu2_choice);
	zassert_equal(TaggedUintBool_bool_c, result.smu2_ref.TaggedUintBool_choice);
	zassert_false(result.smu2_ref.Bool);
	zassert_equal(SafeMemberUnion_smu3_smu3_tstr_c, result.smu3_choice);
	zassert_equal(SafeMemberUnion_smu4_smu4_tstr_c, result.smu4_choice);
	zassert_true(result.smu5_present);
	zassert_equal(TaggedUintBool_bool_c, result.smu5.TaggedUintBool_choice);
	zassert_false(result.smu5.Bool);
	zassert_true(result.smu6_present);
	zassert_equal(0, result.smu6.SmuUints_count);

	ret = cbor_decode_SafeMemberUnion(safe_member_union_payload3,
		sizeof(safe_member_union_payload3), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(safe_member_union_payload3), num_decode);
	zassert_equal(SafeMemberUnion_smu1_smu1_tstr_c, result.smu1_choice);
	zassert_equal(SafeMemberUnion_smu2_smu2_tstr_c, result.smu2_choice);
	zassert_equal(SafeMemberUnion_smu3_smu3_cbor_c, result.smu3_choice);
	zassert_equal(SafeMemberUnion_smu4_smu4_uint_c, result.smu4_choice);
	zassert_equal(2, result.smu4_uint_count);
	zassert_false(result.smu5_present);
	zassert_true(result.smu6_present);
	zassert_equal(0, result.smu6.SmuUints_count);

	ret = cbor_decode_SafeMemberUnion(safe_member_union_payload4_inv,
		sizeof(safe_member_union_payload4_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_SafeMemberUnion(safe_member_union_payload5_inv,
		sizeof(safe_member_union_payload5_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
	ret = cbor_decode_SafeMemberUnion(safe_member_union_payload6_inv,
		sizeof(safe_member_union_payload6_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, ret, "%s\n", zcbor_error_str(ret));
}


ZTEST(cbor_decode_test5, test_maps_optional_elem)
{
	uint8_t two_maps_payload1[] = {LIST(2),
		MAP(1), 0x61, '1', 0, END
		MAP(1), 0x61, '2', 1, END
		END
	};
	uint8_t two_maps_payload2[] = {LIST(1),
		MAP(1), 0x61, '2', 1, END
		END
	};

	struct TwoMaps result;
	size_t num_decode;
	int ret;

	ret = cbor_decode_TwoMaps(two_maps_payload1,
		sizeof(two_maps_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(two_maps_payload1), num_decode, NULL);

	ret = cbor_decode_TwoMaps(two_maps_payload2,
		sizeof(two_maps_payload2), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%s\n", zcbor_error_str(ret));
	zassert_equal(sizeof(two_maps_payload2), num_decode, NULL);
}


/** Regression test for FLOATs not being included in range_check_condition() */
ZTEST(cbor_decode_test5, test_opt_float_then_int)
{
	uint8_t mandint_only[] = {LIST(1), 0x07, END};
	uint8_t valid_payload[] = {LIST(2),
		0xFB, 0x40, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, /* 3.0 */
		0x07,
		END
	};
	uint8_t invalid_float_payload[] = {LIST(2),
		0xFB, 0x40, 0x2E, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, /* 15.0 */
		0x07,
		END
	};
	struct OptFloatThenInt result;
	int ret;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptFloatThenInt(mandint_only,
		sizeof(mandint_only), &result, &num_decode));
	zassert_equal(sizeof(mandint_only), num_decode, NULL);
	zassert_false(result.optfloat_present);
	zassert_equal(7, result.mandint);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptFloatThenInt(valid_payload,
		sizeof(valid_payload), &result, &num_decode));
	zassert_equal(sizeof(valid_payload), num_decode, NULL);
	zassert_true(result.optfloat_present);
	zassert_equal(3.0, result.optfloat);
	zassert_equal(7, result.mandint);

	ret = cbor_decode_OptFloatThenInt(invalid_float_payload,
		sizeof(invalid_float_payload), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
}


/** Regression test for FLOATs not being included in range_check_condition() */
ZTEST(cbor_decode_test5, test_opt_float_union)
{
	uint8_t absent_payload[] = {LIST(0), END};
	uint8_t branch1_payload[] = {LIST(1),
		0xFB, 0x40, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, /* 3.0 */
		END
	};
	uint8_t branch2_payload[] = {LIST(1),
		0xFB, 0x40, 0x1A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, /* 6.5 */
		END
	};
	uint8_t invalid_float_payload[] = {LIST(1),
		0xFB, 0x40, 0x2E, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, /* 15.0 */
		END
	};
	struct OptFloatUnion result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptFloatUnion(absent_payload,
		sizeof(absent_payload), &result, &num_decode));
	zassert_equal(sizeof(absent_payload), num_decode, NULL);
	zassert_false(result.foo_present);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptFloatUnion(branch1_payload,
		sizeof(branch1_payload), &result, &num_decode));
	zassert_equal(sizeof(branch1_payload), num_decode, NULL);
	zassert_true(result.foo_present);
	zassert_equal(OptFloatUnion_foo_oneToFive_c, result.foo.foo_choice);
	zassert_equal(3.0, result.foo.oneToFive);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptFloatUnion(branch2_payload,
		sizeof(branch2_payload), &result, &num_decode));
	zassert_equal(sizeof(branch2_payload), num_decode, NULL);
	zassert_true(result.foo_present);
	zassert_equal(OptFloatUnion_foo_sixToTen_c, result.foo.foo_choice);
	zassert_equal(6.5, result.foo.sixToTen);

	int res = cbor_decode_OptFloatUnion(invalid_float_payload,
		sizeof(invalid_float_payload), &result, &num_decode);
	zassert_equal(ARR_ERR1, res, "%s\n", zcbor_error_str(res));
}


ZTEST(cbor_decode_test5, test_wrap_list_group_opt)
{
	uint8_t present_payload[] = {LIST(2), 0x01, 0x02, END};
	uint8_t absent_payload[] = {LIST(0), END};
	struct WrapListGroupOpt1 result1;
	struct InnerPairOpt result2;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_WrapListGroupOpt1(present_payload,
		sizeof(present_payload), &result1, &num_decode), NULL);
	zassert_equal(sizeof(present_payload), num_decode, NULL);
	zassert_true(result1.inner1_present);
	zassert_equal(1, result1.inner1.left, NULL);
	zassert_equal(2, result1.inner1.right, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_WrapListGroupOpt2(present_payload,
		sizeof(present_payload), &result2, &num_decode), NULL);
	zassert_equal(sizeof(present_payload), num_decode, NULL);
	zassert_true(result2.InnerPairOpt_present);
	zassert_equal(1, result2.InnerPairOpt.left, NULL);
	zassert_equal(2, result2.InnerPairOpt.right, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_WrapListGroupOpt1(absent_payload,
		sizeof(absent_payload), &result1, &num_decode), NULL);
	zassert_equal(sizeof(absent_payload), num_decode, NULL);
	zassert_false(result1.inner1_present);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_WrapListGroupOpt2(absent_payload,
		sizeof(absent_payload), &result2, &num_decode), NULL);
	zassert_equal(sizeof(absent_payload), num_decode, NULL);
	zassert_false(result2.InnerPairOpt_present);
}


ZTEST(cbor_decode_test5, test_wrap_list_group_opt_mult)
{
	uint8_t present_payload[] = {LIST(4), 0x01, 0x02, 0x03, 0x04, END};
	struct WrapListGroupOptMult result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_WrapListGroupOptMult(present_payload,
		sizeof(present_payload), &result, &num_decode), NULL);
	zassert_equal(sizeof(present_payload), num_decode, NULL);
	zassert_true(result.WrapListGroupOptMult_present);
	zassert_equal(2, result.WrapListGroupOptMult.inner_count, NULL);
	zassert_equal(1, result.WrapListGroupOptMult.inner[0].left, NULL);
	zassert_equal(2, result.WrapListGroupOptMult.inner[0].right, NULL);
	zassert_equal(3, result.WrapListGroupOptMult.inner[1].left, NULL);
	zassert_equal(4, result.WrapListGroupOptMult.inner[1].right, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_WrapListGroupOptMult(NULL,
		0, &result, &num_decode), NULL);
	zassert_equal(0, num_decode, NULL);
	zassert_false(result.WrapListGroupOptMult_present);
}


ZTEST(cbor_decode_test5, test_opt_cbor)
{
	uint8_t present_payload[] = {LIST(1), 0x42, 0x18, 0x2A, END}; /* bstr containing int 42 */
	uint8_t absent_payload[] = {LIST(0), END};
	struct OptCbor result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptCbor(present_payload,
		sizeof(present_payload), &result, &num_decode), NULL);
	zassert_equal(sizeof(present_payload), num_decode, NULL);
	zassert_true(result.cbor_present);
	zassert_equal(42, result.cbor.cbor_cbor, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptCbor(absent_payload,
		sizeof(absent_payload), &result, &num_decode), NULL);
	zassert_equal(sizeof(absent_payload), num_decode, NULL);
	zassert_false(result.cbor_present);
}


ZTEST(cbor_decode_test5, test_opt_type_union)
{
	uint8_t none_payload[] = {LIST(1), 0xF6, END};
	uint8_t all_payload1[] = {LIST(4),
		0x05, 0x62, 'h', 'i',
		0xFB, 0x3F, 0xF8, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, /* 1.5 */
		0xF6, END
	};
	uint8_t all_payload2[] = {LIST(4), 0xF5, 0x22, 0x42, 0x01, 0x02, 0xF6, END};
	uint8_t second_payload[] = {LIST(2), 0x22, 0xF6, END};
	uint8_t third_payload[] = {LIST(2), 0x41, 0x01, 0xF6, END};
	uint8_t inv_payload[] = {LIST(3), 0x05, 0x05, 0xF6, END};
	struct OptTypeUnion result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptTypeUnion(none_payload,
		sizeof(none_payload), &result, &num_decode));
	zassert_equal(sizeof(none_payload), num_decode);
	zassert_false(result.uint_or_bool_present);
	zassert_false(result.tstr_or_nint_present);
	zassert_false(result.named_present);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptTypeUnion(all_payload1,
		sizeof(all_payload1), &result, &num_decode));
	zassert_equal(sizeof(all_payload1), num_decode);
	zassert_true(result.uint_or_bool_present);
	zassert_equal(OptTypeUnion_uint_or_bool_uint_c, result.uint_or_bool.uint_or_bool_choice);
	zassert_equal(5, result.uint_or_bool.uint);
	zassert_true(result.tstr_or_nint_present);
	zassert_equal(OptTypeUnion_tstr_or_nint_tstr_c, result.tstr_or_nint.tstr_or_nint_choice);
	zassert_equal(2, result.tstr_or_nint.tstr.len);
	zassert_mem_equal("hi", result.tstr_or_nint.tstr.value, 2);
	zassert_true(result.named_present);
	zassert_equal(OptTypeUnion_named_OptTypeUnionFloat_m_c, result.named.named_choice);
	zassert_equal(1.5, result.named.OptTypeUnionFloat_m);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptTypeUnion(all_payload2,
		sizeof(all_payload2), &result, &num_decode));
	zassert_equal(sizeof(all_payload2), num_decode);
	zassert_true(result.uint_or_bool_present);
	zassert_equal(OptTypeUnion_uint_or_bool_bool_c, result.uint_or_bool.uint_or_bool_choice);
	zassert_true(result.uint_or_bool.Bool);
	zassert_true(result.tstr_or_nint_present);
	zassert_equal(OptTypeUnion_tstr_or_nint_nint_c, result.tstr_or_nint.tstr_or_nint_choice);
	zassert_equal(-3, result.tstr_or_nint.nint);
	zassert_true(result.named_present);
	zassert_equal(OptTypeUnion_named_OptTypeUnionBstr_m_c, result.named.named_choice);
	zassert_equal(2, result.named.OptTypeUnionBstr_m.len);
	zassert_mem_equal(&all_payload2[4], result.named.OptTypeUnionBstr_m.value, 2);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptTypeUnion(second_payload,
		sizeof(second_payload), &result, &num_decode));
	zassert_equal(sizeof(second_payload), num_decode);
	zassert_false(result.uint_or_bool_present);
	zassert_true(result.tstr_or_nint_present);
	zassert_equal(OptTypeUnion_tstr_or_nint_nint_c, result.tstr_or_nint.tstr_or_nint_choice);
	zassert_equal(-3, result.tstr_or_nint.nint);
	zassert_false(result.named_present);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_OptTypeUnion(third_payload,
		sizeof(third_payload), &result, &num_decode));
	zassert_equal(sizeof(third_payload), num_decode);
	zassert_false(result.uint_or_bool_present);
	zassert_false(result.tstr_or_nint_present);
	zassert_true(result.named_present);
	zassert_equal(OptTypeUnion_named_OptTypeUnionBstr_m_c, result.named.named_choice);
	zassert_equal(1, result.named.OptTypeUnionBstr_m.len);

	int ret = cbor_decode_OptTypeUnion(inv_payload, sizeof(inv_payload), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_TYPE, ret, "%s\n", zcbor_error_str(ret));
}


ZTEST(cbor_decode_test5, test_cbor_bstr_list)
{
	uint8_t cbor_bstr_list_payload1[] = {LIST(1),
		STR_LEN(0x49, 1), LIST(2), 0x18, 42, 0x65, 'h', 'e', 'l', 'l', 'o', END
		END
	};
	uint8_t cbor_bstr_list_payload2_inv[] = {LIST(1),
		STR_LEN(0x49, 1), LIST(2), 0x18, 42, 0x45, 'h', 'e', 'l', 'l', 'o', END
		END
	};

	struct CborBstrList result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_CborBstrList(cbor_bstr_list_payload1,
		sizeof(cbor_bstr_list_payload1), &result, &num_decode));

	zassert_true(result.bstr_present);
	zassert_equal(STR_LEN(9, 1), result.bstr.bstr.len);
	zassert_mem_equal(&cbor_bstr_list_payload1[2], result.bstr.bstr.value, result.bstr.bstr.len);
	zassert_equal(42, result.bstr.Int);
	zassert_equal(5, result.bstr.tstr.len);
	zassert_mem_equal("hello", result.bstr.tstr.value, result.bstr.tstr.len);

	int ret = cbor_decode_CborBstrList(cbor_bstr_list_payload2_inv,
		sizeof(cbor_bstr_list_payload2_inv), &result, &num_decode);
	zassert_equal(ARR_ERR1, ret, "%s\n", zcbor_error_str(ret));
}


ZTEST(cbor_decode_test5, test_cbor_bstr_map)
{
	uint8_t bstr_map_payload1[] = {
		STR_LEN(0x44, 1),
			MAP(1),
				0x61, '1', 0,
			END
	};
	uint8_t bstr_map_payload2_inv[] = {
		STR_LEN(0x47, 1),
			MAP(1),
				0x61, '1', 0,
			END
			/* superfluous bstr bytes -> */ 0, 0, 0,
	};

	struct BstrMap result;
	size_t num_decode;

	int err = cbor_decode_BstrMap(bstr_map_payload1, sizeof(bstr_map_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, err, "%s\n", zcbor_error_str(err));
	zassert_equal(sizeof(bstr_map_payload1), num_decode, NULL);
	zassert_equal(0, result.BstrMap_cbor);
	zassert_equal(STR_LEN(4, 1), result.BstrMap.len);
	zassert_mem_equal(&bstr_map_payload1[1], result.BstrMap.value, result.BstrMap.len);

	err = cbor_decode_BstrMap(bstr_map_payload2_inv, sizeof(bstr_map_payload2_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_PAYLOAD_NOT_CONSUMED, err, "%s\n", zcbor_error_str(err));
}


ZTEST(cbor_decode_test5, test_cbor_ambig_map)
{
	uint8_t ambig_map_payload1[] = {
		MAP(1),
			0x61, '1', 1,
		END
	};
	uint8_t ambig_map_payload2[] = {
		MAP(1),
			0x61, '2', 2,
		END
	};
	uint8_t ambig_map_payload3[] = {
		MAP(2),
			0x61, '2', 3,
			0x61, '3', 4,
		END
	};
	struct AmbigMap result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_AmbigMap(ambig_map_payload1,
		sizeof(ambig_map_payload1), &result, &num_decode), NULL);
	zassert_equal(AmbigMap_map1_m_c, result.AmbigMap_choice, NULL);
	zassert_equal(1, result.map1_m, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_AmbigMap(ambig_map_payload2,
		sizeof(ambig_map_payload2), &result, &num_decode), NULL);
	zassert_equal(AmbigMap_map2_m_c, result.AmbigMap_choice, NULL);
	zassert_equal(2, result.map2_m, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_AmbigMap(ambig_map_payload3,
		sizeof(ambig_map_payload3), &result, &num_decode), NULL);
	zassert_equal(AmbigMap_map3_m_c, result.AmbigMap_choice, NULL);
	zassert_equal(3, result.map3_m._2, NULL);
	zassert_equal(4, result.map3_m._3, NULL);
}


ZTEST(cbor_decode_test5, test_cbor_bstr_map_union)
{
	uint8_t bstr_map_union_payload1[] = {
		STR_LEN(0x44, 1),
			MAP(1),
				0x61, '1', 1,
			END
	};
	uint8_t bstr_map_union_payload2[] = {
		STR_LEN(0x44, 1),
			MAP(1),
				0x61, '2', 2,
			END
	};
	uint8_t bstr_map_union_payload3_inv[] = {
		STR_LEN(0x43, 1),
			MAP(1),
				0x61, '2', 2,
			END
	};
	uint8_t bstr_map_union_payload4_inv[] = {
		STR_LEN(0x44, 1),
			MAP(1),
				0x61, '3', 3,
			END
	};

	struct BstrMapUnion result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_BstrMapUnion(bstr_map_union_payload1,
		sizeof(bstr_map_union_payload1), &result, &num_decode));
	zassert_equal(BstrMapUnion_map1_bstr_c, result.BstrMapUnion_choice, NULL);
	zassert_equal(1, result.map1_bstr_cbor, NULL);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_BstrMapUnion(bstr_map_union_payload2,
		sizeof(bstr_map_union_payload2), &result, &num_decode));
	zassert_equal(BstrMapUnion_map2_bstr_c, result.BstrMapUnion_choice, NULL);
	zassert_equal(2, result.map2_bstr_cbor, NULL);

	int ret = cbor_decode_BstrMapUnion(bstr_map_union_payload3_inv,
		sizeof(bstr_map_union_payload3_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_NO_PAYLOAD, ret, "%s\n", zcbor_error_str(ret));

	ret = cbor_decode_BstrMapUnion(bstr_map_union_payload4_inv,
		sizeof(bstr_map_union_payload4_inv), &result, &num_decode);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, ret, "%s\n", zcbor_error_str(ret));
}


/* Regression test for issue #416 */
ZTEST(cbor_decode_test5, test_map_opt_elem1)
{
	uint8_t map_opt_elem1_payload1[] = {
		MAP(2),
			0x61, 'a', 0x40,
			0x61, 'b', 0x40,
		END
	};
	uint8_t map_opt_elem1_payload2[] = {
		MAP(3),
			0x61, 'a', 0x40,
			0x61, 'b', 0x40,
			0x61, 'c', 0x40,
		END
	};
	uint8_t map_opt_elem1_payload3_inv[] = {
		MAP(2),
			0x61, 'a', 0x40,
			0x61, 'c', 0x40,
		END
	};

	struct MapOptElemRoot result;
	size_t num_decode;

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapOptElem1(map_opt_elem1_payload1,
		sizeof(map_opt_elem1_payload1), &result, &num_decode), NULL);
	zassert_false(result.third_present);
	zassert_equal(0, result.first.len);
	zassert_equal(0, result.second.len);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapOptElem1(map_opt_elem1_payload2,
		sizeof(map_opt_elem1_payload2), &result, &num_decode), NULL);
	zassert_true(result.third_present);
	zassert_equal(0, result.first.len);
	zassert_equal(0, result.second.len);
	zassert_equal(0, result.third.len);

	zassert_equal(ZCBOR_ERR_WRONG_VALUE, cbor_decode_MapOptElem1(map_opt_elem1_payload3_inv,
		sizeof(map_opt_elem1_payload3_inv), &result, &num_decode), NULL);
}


/* Regression test for issue #526 */
ZTEST(cbor_decode_test5, test_map_indirect)
{
	uint8_t map_indirect_payload1[] = {
		MAP(2),
			0x00, 0x00,
			0x01, 0x01,
		END
	};
	uint8_t map_indirect_payload2[] = {
		MAP(2),
			0x00, 0x01,
			0x01, 0x00,
		END
	};

	struct MapIndirect result;
	size_t num_decode;

	int ret = cbor_decode_MapIndirect(map_indirect_payload1,
		sizeof(map_indirect_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\n", ret);
	zassert_equal(Group1_zero_c, result.Group1_m.Group1_choice);
	zassert_equal(MapIndirect_uint1union_one_c, result.uint1union_choice);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapIndirect(map_indirect_payload2,
		sizeof(map_indirect_payload2), &result, &num_decode), NULL);
	zassert_equal(Group1_one_c, result.Group1_m.Group1_choice);
	zassert_equal(MapIndirect_uint1union_zero_c, result.uint1union_choice);
}


/* Regression test for issue #527 */
ZTEST(cbor_decode_test5, test_map_opt_elem2)
{
	uint8_t map_opt_elem2_payload1[] = {
		MAP(2),
			0x00, MAP(1), 0x00, 1, END
			0x01, MAP(0), END
		END
	};
	uint8_t map_opt_elem2_payload2[] = {
		MAP(2),
			0x00, MAP(1), 0x00, 1, END
			0x01, MAP(1), 0x00, 2, END
		END
	};

	struct MapOptElem2 result;
	size_t num_decode;

	int ret = cbor_decode_MapOptElem2(map_opt_elem2_payload1,
		sizeof(map_opt_elem2_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\n", ret);
	zassert_false(result.Map2Opt_m.uint0int_present);
	zassert_equal(1, result.Map1_m);

	zassert_equal(ZCBOR_SUCCESS, cbor_decode_MapOptElem2(map_opt_elem2_payload2,
		sizeof(map_opt_elem2_payload2), &result, &num_decode), NULL);
	zassert_true(result.Map2Opt_m.uint0int_present);
	zassert_equal(1, result.Map1_m);
	zassert_equal(2, result.Map2Opt_m.uint0int);
}


/* Regression test for issue #586 */
ZTEST(cbor_decode_test5, test_map3)
{
	uint8_t map3_payload1[] = {
		MAP(1),
			0x65, 'i', 'n', 'n', 'e', 'r', LIST(1), MAP(1),
				0x61, '1', 5,
			END END
		END
	};

#ifdef CONFIG_64BIT
	int64_t result;
#else
	int32_t result;
#endif
	size_t num_decode;

	int ret = cbor_decode_Map3(map3_payload1,
		sizeof(map3_payload1), &result, &num_decode);
	zassert_equal(ZCBOR_SUCCESS, ret, "%d\n", ret);
	zassert_equal(5, result);
}


/* Decode payload, and check the return value and, on success, that all of it was consumed. */
#define CHECK_DECODE(type, payload, result, exp_ret) do { \
	size_t num_decode; \
	int ret = cbor_decode_##type(payload, sizeof(payload), result, &num_decode); \
	zassert_equal(exp_ret, ret, #payload ": %d\n", ret); \
	if (ret == ZCBOR_SUCCESS) { \
		zassert_equal(sizeof(payload), num_decode, #payload "\n"); \
	} \
} while (0)

#define FLOAT_1_5 0xFB, 0x3F, 0xF8, 0, 0, 0, 0, 0, 0


/* The tests below check that exact counts are enforced on elements that have no count
 * member, with one too few and one too many repetitions of each element. */
ZTEST(cbor_decode_test5, test_exact_count)
{
	uint8_t payload1[] = {
		LIST(8), 5, 5, 0xF6, 0xF6, 0x01, 0x61, 'x',
			LIST(2), 0x62, 'a', 'b', 0x62, 'a', 'b', END
			7,
		END
	};
	uint8_t payload2[] = {LIST(7), 5, 5, 0xF6, 0xF6, 0x01, 0x02, 7, END};
	uint8_t five1_inv[] = {LIST(6), 5, 0xF6, 0xF6, 0x01, 0x02, 7, END};
	uint8_t five3_inv[] = {LIST(8), 5, 5, 5, 0xF6, 0xF6, 0x01, 0x02, 7, END};
	uint8_t nil1_inv[] = {LIST(6), 5, 5, 0xF6, 0x01, 0x02, 7, END};
	uint8_t nil3_inv[] = {LIST(8), 5, 5, 0xF6, 0xF6, 0xF6, 0x01, 0x02, 7, END};
	uint8_t any3_inv[] = {LIST(8), 5, 5, 0xF6, 0xF6, 0x01, 0x02, 0x03, 7, END};
	uint8_t ab1_inv[] = {
		LIST(8), 5, 5, 0xF6, 0xF6, 0x01, 0x02,
			LIST(1), 0x62, 'a', 'b', END
			7,
		END
	};
	uint8_t ab3_inv[] = {
		LIST(8), 5, 5, 0xF6, 0xF6, 0x01, 0x02,
			LIST(3), 0x62, 'a', 'b', 0x62, 'a', 'b', 0x62, 'a', 'b', END
			7,
		END
	};
	struct ExactCount result;

	CHECK_DECODE(ExactCount, payload1, &result, ZCBOR_SUCCESS);
	zassert_true(result.ab_tstr_l_present, NULL);
	zassert_equal(7, result.last, NULL);
	CHECK_DECODE(ExactCount, payload2, &result, ZCBOR_SUCCESS);
	zassert_false(result.ab_tstr_l_present, NULL);
	zassert_equal(7, result.last, NULL);

	CHECK_DECODE(ExactCount, five1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCount, five3_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCount, nil1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCount, nil3_inv, &result, ARR_ERR1);
	CHECK_DECODE(ExactCount, any3_inv, &result, ARR_ERR1);
	CHECK_DECODE(ExactCount, ab1_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCount, ab3_inv, &result, ZCBOR_ERR_WRONG_TYPE);
}


ZTEST(cbor_decode_test5, test_exact_count_simples)
{
	uint8_t payload1[] = {
		LIST(8), 0xF7, 0xF7, 0xF5, 0xF5, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t undef1_inv[] = {
		LIST(7), 0xF7, 0xF5, 0xF5, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t undef3_inv[] = {
		LIST(9), 0xF7, 0xF7, 0xF7, 0xF5, 0xF5, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t true1_inv[] = {
		LIST(7), 0xF7, 0xF7, 0xF5, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t true3_inv[] = {
		LIST(9), 0xF7, 0xF7, 0xF5, 0xF5, 0xF5, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t false1_inv[] = {
		LIST(7), 0xF7, 0xF7, 0xF5, 0xF5, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t false3_inv[] = {
		LIST(9), 0xF7, 0xF7, 0xF5, 0xF5, 0xF4, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, END
	};
	uint8_t float1_inv[] = {
		LIST(7), 0xF7, 0xF7, 0xF5, 0xF5, 0xF4, 0xF4, FLOAT_1_5, END
	};
	uint8_t float3_inv[] = {
		LIST(9), 0xF7, 0xF7, 0xF5, 0xF5, 0xF4, 0xF4, FLOAT_1_5, FLOAT_1_5, FLOAT_1_5, END
	};

	CHECK_DECODE(ExactCountSimples, payload1, NULL, ZCBOR_SUCCESS);
	CHECK_DECODE(ExactCountSimples, undef1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, undef3_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, true1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, true3_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, false1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, false3_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, float1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountSimples, float3_inv, NULL, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_bstr)
{
	uint8_t payload1[] = {LIST(2), 0x42, 'a', 'b', 0x42, 'a', 'b', END};
	uint8_t bstr1_inv[] = {LIST(1), 0x42, 'a', 'b', END};
	uint8_t bstr3_inv[] = {LIST(3), 0x42, 'a', 'b', 0x42, 'a', 'b', 0x42, 'a', 'b', END};

	CHECK_DECODE(ExactCountBstr, payload1, NULL, ZCBOR_SUCCESS);
	CHECK_DECODE(ExactCountBstr, bstr1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountBstr, bstr3_inv, NULL, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_any)
{
	uint8_t payload1[] = {LIST(2), 1, 0xF6, END};
	uint8_t any1_inv[] = {LIST(1), 1, END};
	uint8_t any3_inv[] = {LIST(3), 1, 0xF6, 2, END};

	CHECK_DECODE(ExactCountAny, payload1, NULL, ZCBOR_SUCCESS);
	CHECK_DECODE(ExactCountAny, any1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountAny, any3_inv, NULL, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_one)
{
	uint8_t payload1[] = {LIST(5), 5, 0xF6, 6, 7, 1, END};
	uint8_t five0_inv[] = {LIST(4), 0xF6, 6, 7, 1, END};
	uint8_t five2_inv[] = {LIST(6), 5, 5, 0xF6, 6, 7, 1, END};
	uint8_t nil0_inv[] = {LIST(4), 5, 6, 7, 1, END};
	uint8_t nil2_inv[] = {LIST(6), 5, 0xF6, 0xF6, 6, 7, 1, END};
	uint8_t group0_inv[] = {LIST(3), 5, 0xF6, 1, END};
	uint8_t group2_inv[] = {LIST(7), 5, 0xF6, 6, 7, 6, 7, 1, END};
	struct ExactCountOne result;

	CHECK_DECODE(ExactCountOne, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(1, result.last, NULL);
	CHECK_DECODE(ExactCountOne, five0_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOne, five2_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOne, nil0_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOne, nil2_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOne, group0_inv, &result, ZCBOR_ERR_WRONG_VALUE);
	CHECK_DECODE(ExactCountOne, group2_inv, &result, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_opt_exact_count)
{
	uint8_t payload1[] = {LIST(1), 5, END};
	uint8_t payload2[] = {LIST(2), 5, 5, END};
	uint8_t payload3[] = {LIST(3), 5, 5, 6, END};
	uint8_t payload4_inv[] = {LIST(4), 5, 5, 5, 5, END};
	struct OptExactCount result;

	CHECK_DECODE(OptExactCount, payload1, &result, ZCBOR_SUCCESS);
	zassert_false(result.ExactCount5_m_present, NULL);
	zassert_true(result.uint_present, NULL);
	zassert_equal(5, result.uint, NULL);

	CHECK_DECODE(OptExactCount, payload2, &result, ZCBOR_SUCCESS);
	zassert_true(result.ExactCount5_m_present, NULL);
	zassert_false(result.uint_present, NULL);

	CHECK_DECODE(OptExactCount, payload3, &result, ZCBOR_SUCCESS);
	zassert_true(result.ExactCount5_m_present, NULL);
	zassert_true(result.uint_present, NULL);
	zassert_equal(6, result.uint, NULL);

	CHECK_DECODE(OptExactCount, payload4_inv, &result, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_ref)
{
	uint8_t payload1[] = {LIST(A), 5, 5, 6, 6, 6, 7, 7, 7, 7, 1, END};
	uint8_t five1_inv[] = {LIST(9), 5, 6, 6, 6, 7, 7, 7, 7, 1, END};
	uint8_t five3_inv[] = {LIST(B), 5, 5, 5, 6, 6, 6, 7, 7, 7, 7, 1, END};
	uint8_t six2_inv[] = {LIST(9), 5, 5, 6, 6, 7, 7, 7, 7, 1, END};
	uint8_t six4_inv[] = {LIST(B), 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 1, END};
	uint8_t seven3_inv[] = {LIST(9), 5, 5, 6, 6, 6, 7, 7, 7, 1, END};
	uint8_t seven5_inv[] = {LIST(B), 5, 5, 6, 6, 6, 7, 7, 7, 7, 7, 1, END};
	struct ExactCountRef result;

	CHECK_DECODE(ExactCountRef, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(1, result.last, NULL);
	CHECK_DECODE(ExactCountRef, five1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountRef, five3_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountRef, six2_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountRef, six4_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountRef, seven3_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountRef, seven5_inv, &result, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_opt_ref)
{
	uint8_t payload1[] = {LIST(1), 0x61, 'x', END};
	uint8_t payload2[] = {LIST(7), 7, 7, 8, 8, 8, 8, 0x61, 'x', END};
	uint8_t seven1_inv[] = {LIST(2), 7, 0x61, 'x', END};
	uint8_t seven3_inv[] = {LIST(4), 7, 7, 7, 0x61, 'x', END};
	uint8_t eight1_inv[] = {LIST(2), 8, 0x61, 'x', END};
	uint8_t eight3_inv[] = {LIST(6), 7, 7, 8, 8, 8, 0x61, 'x', END};
	struct ExactCountOptRef result;

	CHECK_DECODE(ExactCountOptRef, payload1, &result, ZCBOR_SUCCESS);
	zassert_false(result.ExactCount7_m_present, NULL);
	zassert_equal(0, result.ExactCount8_m_count, NULL);
	CHECK_DECODE(ExactCountOptRef, payload2, &result, ZCBOR_SUCCESS);
	zassert_true(result.ExactCount7_m_present, NULL);
	zassert_equal(2, result.ExactCount8_m_count, NULL);
	CHECK_DECODE(ExactCountOptRef, seven1_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOptRef, seven3_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOptRef, eight1_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountOptRef, eight3_inv, &result, ZCBOR_ERR_WRONG_TYPE);
}


ZTEST(cbor_decode_test5, test_exact_count_nested)
{
	uint8_t payload1[] = {
		LIST(7), LIST(2), 5, 5, END LIST(2), 5, 5, END 6, 7, 6, 7, LIST(2), 8, 8, END END
	};
	uint8_t outer1_inv[] = {
		LIST(6), LIST(2), 5, 5, END 6, 7, 6, 7, LIST(2), 8, 8, END END
	};
	uint8_t outer3_inv[] = {
		LIST(8), LIST(2), 5, 5, END LIST(2), 5, 5, END LIST(2), 5, 5, END
			6, 7, 6, 7, LIST(2), 8, 8, END END
	};
	uint8_t inner1_inv[] = {
		LIST(7), LIST(2), 5, 5, END LIST(1), 5, END 6, 7, 6, 7, LIST(2), 8, 8, END END
	};
	uint8_t inner3_inv[] = {
		LIST(7), LIST(3), 5, 5, 5, END LIST(2), 5, 5, END 6, 7, 6, 7, LIST(2), 8, 8, END END
	};
	uint8_t group1_inv[] = {
		LIST(5), LIST(2), 5, 5, END LIST(2), 5, 5, END 6, 7, LIST(2), 8, 8, END END
	};
	uint8_t group3_inv[] = {
		LIST(9), LIST(2), 5, 5, END LIST(2), 5, 5, END 6, 7, 6, 7, 6, 7,
			LIST(2), 8, 8, END END
	};
	uint8_t rep_inner1_inv[] = {
		LIST(7), LIST(2), 5, 5, END LIST(2), 5, 5, END 6, 7, 6, 7, LIST(1), 8, END END
	};
	uint8_t rep_inner3_inv[] = {
		LIST(7), LIST(2), 5, 5, END LIST(2), 5, 5, END 6, 7, 6, 7, LIST(3), 8, 8, 8, END END
	};
	struct ExactCountNested result;

	CHECK_DECODE(ExactCountNested, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(1, result.uint8_l_count, NULL);
	CHECK_DECODE(ExactCountNested, outer1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountNested, outer3_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountNested, inner1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountNested, inner3_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountNested, group1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountNested, group3_inv, &result, ARR_ERR1);
	CHECK_DECODE(ExactCountNested, rep_inner1_inv, &result, ARR_ERR1);
	CHECK_DECODE(ExactCountNested, rep_inner3_inv, &result, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_map)
{
	uint8_t payload1[] = {MAP(3), 1, 5, 1, 5, 2, LIST(2), 0xF6, 0xF6, END END};
	uint8_t one1_inv[] = {MAP(2), 1, 5, 2, LIST(2), 0xF6, 0xF6, END END};
	uint8_t one3_inv[] = {MAP(4), 1, 5, 1, 5, 1, 5, 2, LIST(2), 0xF6, 0xF6, END END};
	uint8_t nil1_inv[] = {MAP(3), 1, 5, 1, 5, 2, LIST(1), 0xF6, END END};
	uint8_t nil3_inv[] = {MAP(3), 1, 5, 1, 5, 2, LIST(3), 0xF6, 0xF6, 0xF6, END END};

	CHECK_DECODE(ExactCountMap, payload1, NULL, ZCBOR_SUCCESS);
	CHECK_DECODE(ExactCountMap, one1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountMap, one3_inv, NULL, ZCBOR_ERR_WRONG_VALUE);
	CHECK_DECODE(ExactCountMap, nil1_inv, NULL, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountMap, nil3_inv, NULL, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_union)
{
	uint8_t payload1[] = {LIST(2), 5, 5, END};
	uint8_t payload2[] = {LIST(2), 6, 6, END};
	uint8_t payload3[] = {LIST(1), 0x61, 'x', END};
	uint8_t five1_inv[] = {LIST(1), 5, END};
	uint8_t five3_inv[] = {LIST(3), 5, 5, 5, END};
	uint8_t six1_inv[] = {LIST(1), 6, END};
	uint8_t six3_inv[] = {LIST(3), 6, 6, 6, END};
	struct ExactCountUnion result;

	CHECK_DECODE(ExactCountUnion, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(ExactCountUnion_union_uint5_c, result.Union_choice, NULL);
	CHECK_DECODE(ExactCountUnion, payload2, &result, ZCBOR_SUCCESS);
	zassert_equal(ExactCountUnion_union_uint6_c, result.Union_choice, NULL);
	CHECK_DECODE(ExactCountUnion, payload3, &result, ZCBOR_SUCCESS);
	zassert_equal(ExactCountUnion_union_tstr_c, result.Union_choice, NULL);
	CHECK_DECODE(ExactCountUnion, five1_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountUnion, five3_inv, &result, ARR_ERR1);
	CHECK_DECODE(ExactCountUnion, six1_inv, &result, ZCBOR_ERR_WRONG_TYPE);
	CHECK_DECODE(ExactCountUnion, six3_inv, &result, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_rep_union)
{
	uint8_t payload1[] = {LIST(5), 5, 5, 0x61, 'x', 5, 5, END};
	uint8_t five1_inv[] = {LIST(2), 5, 0x61, 'x', END};
	uint8_t five3_inv[] = {LIST(4), 5, 5, 5, 0x61, 'x', END};
	struct ExactCountRepUnion result;

	CHECK_DECODE(ExactCountRepUnion, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(3, result.Union_count, NULL);
	zassert_equal(ExactCountRepUnion_union_uint5_c, result.Union[0].Union_choice, NULL);
	zassert_equal(ExactCountRepUnion_union_tstr_c, result.Union[1].Union_choice, NULL);
	zassert_equal(ExactCountRepUnion_union_uint5_c, result.Union[2].Union_choice, NULL);
	CHECK_DECODE(ExactCountRepUnion, five1_inv, &result, ARR_ERR1);
	CHECK_DECODE(ExactCountRepUnion, five3_inv, &result, ARR_ERR1);
}


ZTEST(cbor_decode_test5, test_exact_count_var)
{
	uint8_t payload1[] = {LIST(4), 0x61, 'x', 5, 5, 0xF5, END};
	uint8_t payload2[] = {LIST(2), 5, 5, END};
	uint8_t five1_inv[] = {LIST(3), 0x61, 'x', 5, 0xF5, END};
	uint8_t five3_inv[] = {LIST(5), 0x61, 'x', 5, 5, 5, 0xF5, END};
	struct ExactCountVar result;

	CHECK_DECODE(ExactCountVar, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(1, result.tstr_count, NULL);
	zassert_equal(1, result.Bool_count, NULL);
	CHECK_DECODE(ExactCountVar, payload2, &result, ZCBOR_SUCCESS);
	zassert_equal(0, result.tstr_count, NULL);
	zassert_equal(0, result.Bool_count, NULL);
	CHECK_DECODE(ExactCountVar, five1_inv, &result, ZCBOR_ERR_ITERATIONS);
	CHECK_DECODE(ExactCountVar, five3_inv, &result, ARR_ERR1);
}


/* String literals with escapes must be expected as their UTF-8 bytes. */
ZTEST(cbor_decode_test5, test_escaped_strings)
{
	/* The UTF-8 bytes of the string literals in EscapedStrings, with all optional elements. */
	uint8_t payload1[] = {LIST(E),
		0x62, 0xc3, 0xa6, /* U+00E6 */
		0x62, 'A', 'b',
		0x63, 0xe2, 0x82, 0xac, /* U+20AC */
		0x64, 0xf0, 0x9f, 0x98, 0x80, /* U+1F600, from a surrogate pair */
		0x64, 0xf0, 0x9f, 0x98, 0x80, /* U+1F600 */
		0x66, 0x5c, 'u', '0', '0', 'e', '6', /* A backslash, then "u00e6" */
		0x63, 0x0a, 0x09, 0x0d, /* Newline, tab, carriage return */
		0x46, 0xc3, 0xa6, 'A', 'b', 0x5c, 0x00,
		0x62, 0xc3, 0xa6, /* With .size 2 */
		0x64, 0xc3, 0xa6, 0xc3, 0xa6, /* With .eq */
		0x62, 'A', 'b', /* esc_union */
		MAP(1), 0x62, 0xc3, 0xa6, 0x43, 0xe2, 0x82, 0xac, END /* esc_map */
		0x64, 0xc3, 0xa6, 'A', 'b', /* esc_default */
		0x43, 0xe2, 0x82, 0xac, /* esc_bdefault */
		END
	};
	/* The same, without the optional elements, and with the other union choice. */
	uint8_t payload2[] = {LIST(C),
		0x62, 0xc3, 0xa6,
		0x62, 'A', 'b',
		0x63, 0xe2, 0x82, 0xac,
		0x64, 0xf0, 0x9f, 0x98, 0x80,
		0x64, 0xf0, 0x9f, 0x98, 0x80,
		0x66, 0x5c, 'u', '0', '0', 'e', '6',
		0x63, 0x0a, 0x09, 0x0d,
		0x46, 0xc3, 0xa6, 'A', 'b', 0x5c, 0x00,
		0x62, 0xc3, 0xa6,
		0x64, 0xc3, 0xa6, 0xc3, 0xa6,
		0x62, 0xc3, 0xa6, /* esc_union */
		MAP(1), 0x62, 0xc3, 0xa6, 0x43, 0xe2, 0x82, 0xac, END
		END
	};
	/* U+00E6 as the single byte 0xe6, which isn't valid UTF-8. */
	uint8_t latin1_inv[] = {LIST(C),
		0x61, 0xe6,
		0x62, 'A', 'b',
		0x63, 0xe2, 0x82, 0xac,
		0x64, 0xf0, 0x9f, 0x98, 0x80,
		0x64, 0xf0, 0x9f, 0x98, 0x80,
		0x66, 0x5c, 'u', '0', '0', 'e', '6',
		0x63, 0x0a, 0x09, 0x0d,
		0x46, 0xc3, 0xa6, 'A', 'b', 0x5c, 0x00,
		0x62, 0xc3, 0xa6,
		0x64, 0xc3, 0xa6, 0xc3, 0xa6,
		0x62, 0xc3, 0xa6,
		MAP(1), 0x62, 0xc3, 0xa6, 0x43, 0xe2, 0x82, 0xac, END
		END
	};
	/* "Ab" as the single byte 0x1b. */
	uint8_t one_byte_inv[] = {LIST(C),
		0x62, 0xc3, 0xa6,
		0x61, 0x1b,
		0x63, 0xe2, 0x82, 0xac,
		0x64, 0xf0, 0x9f, 0x98, 0x80,
		0x64, 0xf0, 0x9f, 0x98, 0x80,
		0x66, 0x5c, 'u', '0', '0', 'e', '6',
		0x63, 0x0a, 0x09, 0x0d,
		0x46, 0xc3, 0xa6, 'A', 'b', 0x5c, 0x00,
		0x62, 0xc3, 0xa6,
		0x64, 0xc3, 0xa6, 0xc3, 0xa6,
		0x62, 0xc3, 0xa6,
		MAP(1), 0x62, 0xc3, 0xa6, 0x43, 0xe2, 0x82, 0xac, END
		END
	};
	const uint8_t ae_ab[] = {0xc3, 0xa6, 'A', 'b'};
	const uint8_t euro[] = {0xe2, 0x82, 0xac};
	struct EscapedStrings result;

	CHECK_DECODE(EscapedStrings, payload1, &result, ZCBOR_SUCCESS);
	zassert_equal(EscapedStrings_esc_union_x41b_tstr_c, result.esc_union_choice);
	zassert_true(result.esc_default_present);
	zassert_true(result.esc_bdefault_present);

	CHECK_DECODE(EscapedStrings, payload2, &result, ZCBOR_SUCCESS);
	zassert_equal(EscapedStrings_esc_union_xe6_tstr_c, result.esc_union_choice);
	zassert_false(result.esc_default_present);
	zassert_false(result.esc_bdefault_present);
	zassert_equal(sizeof(ae_ab), result.esc_default.len);
	zassert_mem_equal(ae_ab, result.esc_default.value, sizeof(ae_ab));
	zassert_equal(sizeof(euro), result.esc_bdefault.len);
	zassert_mem_equal(euro, result.esc_bdefault.value, sizeof(euro));

	CHECK_DECODE(EscapedStrings, latin1_inv, &result, ZCBOR_ERR_WRONG_VALUE);
	CHECK_DECODE(EscapedStrings, one_byte_inv, &result, ZCBOR_ERR_WRONG_VALUE);
}


ZTEST_SUITE(cbor_decode_test5, NULL, NULL, NULL, NULL, NULL);
