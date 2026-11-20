/*
 * Copyright (c) 2023 Nordic Semiconductor ASA
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <zephyr/ztest.h>
#include <zcbor_common.h>
#include <zcbor_encode.h>
#include <zcbor_print.h>
#include "unordered_map_decode.h"
#include <common_test.h>

ZTEST(cbor_decode_testA, test_unordered_map1)
{
	const uint8_t payload_unordered_map1_1[] = {
		MAP(7),
		3, 0x40,
		0x41, 0, LIST(3), 1, 2, 3, END
		2, 0x63, 't', 'w', 'o',
		0x63, 'b', 'a', 'z', 0x63, 'b', 'o', 'z',
		0x41, 2, LIST(0), END
		1, 0x63, 'o', 'n', 'e',
		0x63, 'f', 'o', 'o', 0x63, 'b', 'a', 'r',
		END
	};

	const uint8_t payload_unordered_map1_2[] = {
		MAP(5),
		2, 0x63, 't', 'w', 'o',
		3, 0x40,
		1, 0x63, 'o', 'n', 'e',
		0x63, 'b', 'a', 'z', 0x63, 'b', 'o', 'z',
		0x63, 'f', 'o', 'o', 0x63, 'b', 'a', 'r',
		END
	};

	const uint8_t payload_unordered_map1_inv3[] = {
		MAP(5),
		2, 0x63, 't', 'w', 'o',
		3, 0x40,
		1, 0x63, 'o', 'n', 'f' /* here */,
		0x63, 'b', 'a', 'z', 0x63, 'b', 'o', 'z',
		0x63, 'f', 'o', 'o', 0x63, 'b', 'a', 'r',
		END
	};

	const uint8_t payload_unordered_map1_inv4[] = {
		MAP(6),
		3, 0x40,
		0x63, 'b', 'a', 'z', 0x63, 'b', 'o', 'z',
		0x41, 0, LIST(3), 1, 2, 0x40 /* here */, END
		0x63, 'f', 'o', 'o', 0x63, 'b', 'a', 'r',
		1, 0x63, 'o', 'n', 'e',
		2, 0x63, 't', 'w', 'o',
		END
	};

	struct UnorderedMap1 unordered_map1;

	int err = cbor_decode_UnorderedMap1(payload_unordered_map1_1, sizeof(payload_unordered_map1_1), &unordered_map1, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(3, unordered_map1.UnorderedMap1_intbstr_key);
	zassert_equal(0, unordered_map1.UnorderedMap1_intbstr.len);
	zassert_equal(2, unordered_map1.UnorderedMap1_intlist_m_count);
	zassert_equal(1, unordered_map1.UnorderedMap1_intlist_m[0].UnorderedMap1_intlist_m_key.len);
	zassert_equal(2, unordered_map1.UnorderedMap1_intlist_m[0].UnorderedMap1_intlist_m_key.value[0]);
	zassert_equal(0, unordered_map1.UnorderedMap1_intlist_m[0].UnorderedMap1_intlist_m.intlist_int_count);
	zassert_equal(1, unordered_map1.UnorderedMap1_intlist_m[1].UnorderedMap1_intlist_m_key.len);
	zassert_equal(0, unordered_map1.UnorderedMap1_intlist_m[1].UnorderedMap1_intlist_m_key.value[0]);
	zassert_equal(3, unordered_map1.UnorderedMap1_intlist_m[1].UnorderedMap1_intlist_m.intlist_int_count);
	zassert_equal(1, unordered_map1.UnorderedMap1_intlist_m[1].UnorderedMap1_intlist_m.intlist_int[0]);
	zassert_equal(2, unordered_map1.UnorderedMap1_intlist_m[1].UnorderedMap1_intlist_m.intlist_int[1]);
	zassert_equal(3, unordered_map1.UnorderedMap1_intlist_m[1].UnorderedMap1_intlist_m.intlist_int[2]);

	err = cbor_decode_UnorderedMap1(payload_unordered_map1_2, sizeof(payload_unordered_map1_2), &unordered_map1, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(3, unordered_map1.UnorderedMap1_intbstr_key);
	zassert_equal(0, unordered_map1.UnorderedMap1_intbstr.len);
	zassert_equal(0, unordered_map1.UnorderedMap1_intlist_m_count);

	err = cbor_decode_UnorderedMap1(payload_unordered_map1_inv3, sizeof(payload_unordered_map1_inv3), &unordered_map1, NULL);
	zassert_equal(ZCBOR_ERR_WRONG_VALUE, err, "%s\n", zcbor_error_str(err));

	err = cbor_decode_UnorderedMap1(payload_unordered_map1_inv4, sizeof(payload_unordered_map1_inv4), &unordered_map1, NULL);
	zassert_equal(ZCBOR_ERR_ELEMS_NOT_PROCESSED, err, "%s\n", zcbor_error_str(err));
}

ZTEST(cbor_decode_testA, test_unordered_map2)
{
	const uint8_t payload_unordered_map2_1[] = {
		MAP(4),
		1, 0x61, 'a',
		0x63, 'm', 'a', 'p', MAP(3),
			0x20, 0x40,
			0x21, 0x40,
			0xF4, 0x18, 100,
			END
		0x21, 0xF6,
		2, 0x61, 'b',
		END
	};

	const uint8_t payload_unordered_map2_2[] = {
		MAP(2),
		0x63, 'm', 'a', 'p', MAP(1),
			0xF5, 0x39, 0x12, 0x34,
			END
		0x22, 0xF6,
		END
	};

	const uint8_t payload_unordered_map2_3[] = {
		MAP(3),
		2, 0x66, 'f', 'o', 'o', 'b', 'a', 'r',
		0x63, 'm', 'a', 'p', MAP(2),
			0x21, 0x40,
			0x20, 0x40,
			END
		1, 0x60,
		END
	};

	const uint8_t payload_unordered_map2_inv4[] = {
		MAP(4),
		1, 0x61, 'a',
		0x63, 'm', 'a', 'p', MAP(3),
			0x20, 0x40,
			0x21, 0x40,
			0xF4, 0xF6 /* here */,
			END
		0x21, 0xF6,
		2, 0x61, 'b',
		END
	};

	const uint8_t payload_unordered_map2_inv5[] = {
		MAP(4),
		1, 0x61, 'a',
		0x62, 'm', 'a', /* here */ MAP(3),
			0x20, 0x40,
			0x21, 0x40,
			0xF4, 0x18, 100,
			END
		0x21, 0xF6,
		2, 0x61, 'b',
		END
	};

	struct UnorderedMap2 unordered_map2;

	int err = cbor_decode_UnorderedMap2(payload_unordered_map2_1, sizeof(payload_unordered_map2_1), &unordered_map2, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(3, unordered_map2.UnorderedMap2_typeUnion_m_count);
	zassert_equal(typeUnion_type1_m_c, unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_choice);
	zassert_equal(typeUnion_type2_m_c, unordered_map2.UnorderedMap2_typeUnion_m[1].typeUnion_choice);
	zassert_equal(typeUnion_typeDefault_m_c, unordered_map2.UnorderedMap2_typeUnion_m[2].typeUnion_choice);
	zassert_equal(1, unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_type1_m.len);
	zassert_equal('a', unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_type1_m.value[0]);
	zassert_equal(1, unordered_map2.UnorderedMap2_typeUnion_m[1].typeUnion_type2_m.len);
	zassert_equal('b', unordered_map2.UnorderedMap2_typeUnion_m[1].typeUnion_type2_m.value[0]);
	zassert_equal(-2, unordered_map2.UnorderedMap2_typeUnion_m[2].typeUnion_typeDefault_m.typeDefault_key);
	zassert_true(unordered_map2.map_nint1bstr_present);
	zassert_true(unordered_map2.map_nint2bstr_present);
	zassert_true(unordered_map2.map_boolint_present);
	zassert_equal(0, unordered_map2.map_nint1bstr.len);
	zassert_equal(0, unordered_map2.map_nint2bstr.len);
	zassert_false(unordered_map2.map_boolint.UnorderedMap2_map_boolint_key);
	zassert_equal(100, unordered_map2.map_boolint.map_boolint);

	err = cbor_decode_UnorderedMap2(payload_unordered_map2_2, sizeof(payload_unordered_map2_2), &unordered_map2, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(1, unordered_map2.UnorderedMap2_typeUnion_m_count);
	zassert_equal(typeUnion_typeDefault_m_c, unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_choice);
	zassert_equal(-3, unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_typeDefault_m.typeDefault_key);
	zassert_true(unordered_map2.map_boolint_present);
	zassert_true(unordered_map2.map_boolint.UnorderedMap2_map_boolint_key);
	zassert_equal(-0x1235, unordered_map2.map_boolint.map_boolint);

	err = cbor_decode_UnorderedMap2(payload_unordered_map2_3, sizeof(payload_unordered_map2_3), &unordered_map2, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(2, unordered_map2.UnorderedMap2_typeUnion_m_count);
	zassert_equal(typeUnion_type1_m_c, unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_choice);
	zassert_equal(typeUnion_type2_m_c, unordered_map2.UnorderedMap2_typeUnion_m[1].typeUnion_choice);
	zassert_equal(0, unordered_map2.UnorderedMap2_typeUnion_m[0].typeUnion_type1_m.len);
	zassert_equal(6, unordered_map2.UnorderedMap2_typeUnion_m[1].typeUnion_type2_m.len);
	zassert_mem_equal("foobar", unordered_map2.UnorderedMap2_typeUnion_m[1].typeUnion_type2_m.value, 6);
	zassert_true(unordered_map2.map_nint1bstr_present);
	zassert_true(unordered_map2.map_nint2bstr_present);
	zassert_equal(0, unordered_map2.map_nint1bstr.len);
	zassert_equal(0, unordered_map2.map_nint2bstr.len);

	err = cbor_decode_UnorderedMap2(payload_unordered_map2_inv4, sizeof(payload_unordered_map2_inv4), &unordered_map2, NULL);
	zassert_equal(ZCBOR_ERR_ELEMS_NOT_PROCESSED, err, "%s %d\n", zcbor_error_str(err), err);

	err = cbor_decode_UnorderedMap2(payload_unordered_map2_inv5, sizeof(payload_unordered_map2_inv5), &unordered_map2, NULL);
	zassert_equal(ZCBOR_ERR_ELEM_NOT_FOUND, err, "%s %d\n", zcbor_error_str(err), err);
}


ZTEST(cbor_decode_testA, test_unordered_map3)
{
	uint8_t payload_unordered_map3_1[21000];

	ZCBOR_STATE_E(state_e, 1, payload_unordered_map3_1, sizeof(payload_unordered_map3_1), 0);

	zassert_true(zcbor_map_start_encode(state_e, 2000));
	for (uint32_t i = 1; i <= 1000; i++) {
		zassert_true(zcbor_uint32_put(state_e, i), "%d\n", i);
		zassert_true(zcbor_uint32_put(state_e, i), "%d\n", i);
		zassert_true(zcbor_int32_put(state_e, -i), "%d\n", -i);
		zassert_true(zcbor_int32_put(state_e, -i), "%d\n", -i);
	}
	zassert_true(zcbor_map_end_encode(state_e, 2000));

	struct UnorderedMap3 unordered_map3;

	int err = cbor_decode_UnorderedMap3(payload_unordered_map3_1, sizeof(payload_unordered_map3_1), &unordered_map3, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);

	zassert_equal(1000, unordered_map3.UnorderedMap3_uintuint_count, "%d != %d", 1000, unordered_map3.UnorderedMap3_uintuint_count);
	zassert_equal(1000, unordered_map3.UnorderedMap3_nintnint_count, "%d != %d", 1000, unordered_map3.UnorderedMap3_nintnint_count);
}


ZTEST(cbor_decode_testA, test_unordered_map4)
{
	uint8_t payload_unordered_map4_1[100];
	struct UnorderedMap4 unordered_map4;
	int err;

	/* Valid case */
	ZCBOR_STATE_E(state_e, 1, payload_unordered_map4_1, sizeof(payload_unordered_map4_1), 0);

	zassert_true(zcbor_map_start_encode(state_e, 10));
	for (int32_t i = -1; i >= -6; i--) {
		zassert_true(zcbor_int32_put(state_e, i), "%d\n", i);
		zassert_true(zcbor_bstr_put_lit(state_e, "world"), NULL);
	}
	for (uint32_t i = 1; i <= 6; i++) {
		zassert_true(zcbor_uint32_put(state_e, i), "%d\n", i);
		zassert_true(zcbor_tstr_put_lit(state_e, "hello"), NULL);
	}
	zassert_true(zcbor_map_end_encode(state_e, 6));

	err = cbor_decode_UnorderedMap4(payload_unordered_map4_1, sizeof(payload_unordered_map4_1), &unordered_map4, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);

	zassert_equal(2, unordered_map4.UnorderedMap4_group1_m_count, "%d != %d", 2, unordered_map4.UnorderedMap4_group1_m_count);
	zassert_equal(3, unordered_map4.UnorderedMap4_group1_m[0].group1_count, "%d != %d", 3, unordered_map4.UnorderedMap4_group1_m[0].group1_count);
	zassert_false(unordered_map4.UnorderedMap4_intunion_present);
	for (int32_t i = 0; i < 2; i++) {
		for (int32_t j = 1; j <= 3; j++) {
			zassert_equal(j + (i * 3), unordered_map4.UnorderedMap4_group1_m[i].group1[j - 1].group1_uinttstr_key);
			zassert_equal(-j - (i * 3), unordered_map4.UnorderedMap4_group1_m[i].group1[j - 1].group1_nintbstr_key);
		}
	}

	/* Valid case (tests map elem state backup) */
	ZCBOR_STATE_E(state_e2, 1, payload_unordered_map4_1, sizeof(payload_unordered_map4_1), 0);

	zassert_true(zcbor_map_start_encode(state_e2, 10));
	for (int32_t i = -1; i >= -3; i--) {
		zassert_true(zcbor_int32_put(state_e2, i), "%d\n", i);
		zassert_true(zcbor_bstr_put_lit(state_e2, "world"), NULL);
	}

	/* Put an extra int that will first be attempted to fit into a third iteration of
	   group1, then the backup will clear it so it can be consumed as part of the next
	   line instead. */
	for (uint32_t i = 1; i <= 4; i++) {
		zassert_true(zcbor_uint32_put(state_e2, i), "%d\n", i);
		zassert_true(zcbor_tstr_put_lit(state_e2, "hello"), NULL);
	}
	zassert_true(zcbor_map_end_encode(state_e2, 6));

	err = cbor_decode_UnorderedMap4(payload_unordered_map4_1, sizeof(payload_unordered_map4_1), &unordered_map4, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);

	zassert_equal(1, unordered_map4.UnorderedMap4_group1_m_count, "%d != %d", 1, unordered_map4.UnorderedMap4_group1_m_count);
	zassert_equal(3, unordered_map4.UnorderedMap4_group1_m[0].group1_count, "%d != %d", 3, unordered_map4.UnorderedMap4_group1_m[0].group1_count);
	zassert_true(unordered_map4.UnorderedMap4_intunion_present);
	for (int32_t i = 0; i < 1; i++) {
		for (int32_t j = 1; j <= 3; j++) {
			zassert_equal(j + (i * 3), unordered_map4.UnorderedMap4_group1_m[i].group1[j - 1].group1_uinttstr_key);
			zassert_equal(-j - (i * 3), unordered_map4.UnorderedMap4_group1_m[i].group1[j - 1].group1_nintbstr_key);
		}
	}
	zassert_equal(4, unordered_map4.UnorderedMap4_intunion.UnorderedMap4_intunion_key);

	/* Invalid case */
	ZCBOR_STATE_E(state_e_inv1, 1, payload_unordered_map4_1, sizeof(payload_unordered_map4_1), 0);

	zassert_true(zcbor_map_start_encode(state_e_inv1, 10));
	for (int32_t i = -1; i >= -5; i--) { /* <- Here (Not a multiple of 3 )*/
		zassert_true(zcbor_int32_put(state_e_inv1, i), "%d\n", i);
		zassert_true(zcbor_bstr_put_lit(state_e_inv1, "world"), NULL);
	}
	for (uint32_t i = 1; i <= 6; i++) {
		zassert_true(zcbor_uint32_put(state_e_inv1, i), "%d\n", i);
		zassert_true(zcbor_tstr_put_lit(state_e_inv1, "hello"), NULL);
	}
	zassert_true(zcbor_map_end_encode(state_e_inv1, 6));

	err = cbor_decode_UnorderedMap4(payload_unordered_map4_1, sizeof(payload_unordered_map4_1), &unordered_map4, NULL);
	zassert_equal(ZCBOR_ERR_ELEMS_NOT_PROCESSED, err, "%s %d\n", zcbor_error_str(err), err);


	/* Invalid case */
	ZCBOR_STATE_E(state_e_inv2, 1, payload_unordered_map4_1, sizeof(payload_unordered_map4_1), 0);

	zassert_true(zcbor_map_start_encode(state_e_inv2, 10));
	for (int32_t i = -1; i >= -3; i--) {
		zassert_true(zcbor_int32_put(state_e_inv2, i), "%d\n", i);
		zassert_true(zcbor_bstr_put_lit(state_e_inv2, "world"), NULL);
	}
	for (uint32_t i = 1; i <= 2; i++) { /* <- Here (Not a multiple of 3 )*/
		zassert_true(zcbor_uint32_put(state_e_inv2, i), "%d\n", i);
		zassert_true(zcbor_tstr_put_lit(state_e_inv2, "hello"), NULL);
	}
	zassert_true(zcbor_map_end_encode(state_e_inv2, 6));

	err = cbor_decode_UnorderedMap4(payload_unordered_map4_1, sizeof(payload_unordered_map4_1), &unordered_map4, NULL);
	zassert_equal(ZCBOR_ERR_ITERATIONS, err, "%s %d\n", zcbor_error_str(err), err);
}


ZTEST(cbor_decode_testA, test_unordered_map5)
{
	uint8_t payload_unordered_map5_1[] = {
		MAP(2),
			0x01, 0xF5,
			0x02, MAP(6),
				0x10, 0x40,
				0x11, 0x41, 0x01,
				0x12, 0x42, 0x01, 0x02,
				0x22, MAP(2),
					0x63, 'm', 'a', 'p', MAP(1),
						0xF5, 0x39, 0x12, 0x34,
						END
					0x22, 0xF6,
				END
				0x21, 0x12,
				0x20, 0x02,
			END
		END

	};

	struct UnorderedMap5 unordered_map5;

	int err = cbor_decode_UnorderedMap5(payload_unordered_map5_1, sizeof(payload_unordered_map5_1), &unordered_map5, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
}


ZTEST(cbor_decode_testA, test_unordered_map6)
{
	uint8_t payload_unordered_map6_1[] = {
		MAP(2),
			0x01, 0x10,
			0x03, 0x61, 'a',
		END
	};
	uint8_t payload_unordered_map6_2[] = {
		MAP(2),
			0x04, 0x61, 'b',
			0x01, 0x11,
		END
	};
	uint8_t payload_unordered_map6_3[] = {
		MAP(2),
			0x02, 0x61, 'c',
			0x01, 0x12,
		END
	};

	struct UnorderedMap6 unordered_map6;
	int err;

	err = cbor_decode_UnorderedMap6(payload_unordered_map6_1, sizeof(payload_unordered_map6_1), &unordered_map6, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(union_typechoice3_l_c, unordered_map6.UnorderedMap6_union_choice);
	zassert_equal(0x10, unordered_map6.typechoice3_l_typechoice3);
	zassert_equal(1, unordered_map6.typechoice3_l_uint3tstr.len);
	zassert_equal('a', unordered_map6.typechoice3_l_uint3tstr.value[0]);

	err = cbor_decode_UnorderedMap6(payload_unordered_map6_2, sizeof(payload_unordered_map6_2), &unordered_map6, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(union_typechoice4_l_c, unordered_map6.UnorderedMap6_union_choice);
	zassert_equal(0x11, unordered_map6.typechoice4_l_typechoice4);
	zassert_equal(1, unordered_map6.typechoice4_l_uint4tstr.len);
	zassert_equal('b', unordered_map6.typechoice4_l_uint4tstr.value[0]);

	err = cbor_decode_UnorderedMap6(payload_unordered_map6_3, sizeof(payload_unordered_map6_3), &unordered_map6, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(union_typechoice2_l_c, unordered_map6.UnorderedMap6_union_choice);
	zassert_equal(0x12, unordered_map6.typechoice2_l_typechoice2);
	zassert_equal(1, unordered_map6.typechoice2_l_uint2tstr.len);
	zassert_equal('c', unordered_map6.typechoice2_l_uint2tstr.value[0]);
}


// static void zassert_zcbor_string_equal_lit(const char *expected, const struct zcbor_string *str)
#define zassert_zcbor_string_equal_lit(expected, str) \
do { \
	zassert_equal(strlen(expected), (str)->len, "%d != %d\n", strlen(expected), (str)->len); \
	zassert_mem_equal(expected, (str)->value, (str)->len, "%s != %s\n", expected, (str)->value); \
} while(0)


ZTEST(cbor_decode_testA, test_unordered_map7)
{
	uint8_t payload_unordered_map7_1[500];

	ZCBOR_STATE_E(state_e, 1, payload_unordered_map7_1, sizeof(payload_unordered_map7_1), 0);
	zassert_true(zcbor_map_start_encode(state_e, 300));
	for (int32_t i = 1; i <= 100; i++) {
		zassert_true(zcbor_uint32_put(state_e, i), "%d\n", i);
		zassert_true(zcbor_int32_put(state_e, -i), NULL);
	}
	zassert_true(zcbor_int32_put(state_e, -1), NULL);
	zassert_true(zcbor_tstr_put_lit(state_e, "hello"), NULL);
	zassert_true(zcbor_int32_put(state_e, -2), NULL);
	zassert_true(zcbor_bstr_put_lit(state_e, "world"), NULL);
	zassert_true(zcbor_int32_put(state_e, -10), NULL);
	zassert_true(zcbor_bool_put(state_e, true), NULL);
	zassert_true(zcbor_int32_put(state_e, -11), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_int32_put(state_e, -12), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_int32_put(state_e, -13), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_int32_put(state_e, -14), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_int32_put(state_e, -15), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_int32_put(state_e, -16), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_int32_put(state_e, -17), NULL);
	zassert_true(zcbor_nil_put(state_e, NULL), NULL);
	zassert_true(zcbor_map_end_encode(state_e, 300));

	struct UnorderedMap7 unordered_map7;
	int err;

	err = cbor_decode_UnorderedMap7(payload_unordered_map7_1, sizeof(payload_unordered_map7_1), &unordered_map7, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(100, unordered_map7.UnorderedMap7_uintint_count, "%d != %d", 100, unordered_map7.UnorderedMap7_uintint_count);
	for (int32_t i = 1; i <= 100; i++) {
		zassert_equal(i, unordered_map7.UnorderedMap7_uintint[i - 1].UnorderedMap7_uintint_key);
		zassert_equal(-i, unordered_map7.UnorderedMap7_uintint[i - 1].UnorderedMap7_uintint);
	}
	zassert_equal(5, unordered_map7.UnorderedMap7_union_count, "%d != %d", 5, unordered_map7.UnorderedMap7_union_count);

	zassert_equal(union_nint1tstr_c, unordered_map7.UnorderedMap7_union[0].UnorderedMap7_union_choice);
	zassert_zcbor_string_equal_lit("hello", &unordered_map7.UnorderedMap7_union[0].union_nint1tstr);

	zassert_equal(union_nint2bstr_c, unordered_map7.UnorderedMap7_union[1].UnorderedMap7_union_choice);
	zassert_zcbor_string_equal_lit("world", &unordered_map7.UnorderedMap7_union[1].union_nint2bstr);

	zassert_equal(union_bool_or_nil_m_c, unordered_map7.UnorderedMap7_union[2].UnorderedMap7_union_choice);
	zassert_equal(3, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m_count);
	zassert_equal(-10, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[0].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_bool_c, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[0].union_bool_or_nil_m.bool_or_nil_choice);
	zassert_equal(true, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[0].union_bool_or_nil_m.bool_or_nil_bool);
	zassert_equal(-11, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[1].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[1].union_bool_or_nil_m.bool_or_nil_choice);
	zassert_equal(-12, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[2].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[2].union_bool_or_nil_m[2].union_bool_or_nil_m.bool_or_nil_choice);

	zassert_equal(union_bool_or_nil_m_c, unordered_map7.UnorderedMap7_union[3].UnorderedMap7_union_choice);
	zassert_equal(3, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m_count);
	zassert_equal(-13, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m[0].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m[0].union_bool_or_nil_m.bool_or_nil_choice);
	zassert_equal(-14, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m[1].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m[1].union_bool_or_nil_m.bool_or_nil_choice);
	zassert_equal(-15, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m[2].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[3].union_bool_or_nil_m[2].union_bool_or_nil_m.bool_or_nil_choice);

	zassert_equal(union_bool_or_nil_m_c, unordered_map7.UnorderedMap7_union[4].UnorderedMap7_union_choice);
	zassert_equal(2, unordered_map7.UnorderedMap7_union[4].union_bool_or_nil_m_count);
	zassert_equal(-16, unordered_map7.UnorderedMap7_union[4].union_bool_or_nil_m[0].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[4].union_bool_or_nil_m[0].union_bool_or_nil_m.bool_or_nil_choice);
	zassert_equal(-17, unordered_map7.UnorderedMap7_union[4].union_bool_or_nil_m[1].UnorderedMap7_union_bool_or_nil_m_key);
	zassert_equal(bool_or_nil_nil_c, unordered_map7.UnorderedMap7_union[4].union_bool_or_nil_m[1].union_bool_or_nil_m.bool_or_nil_choice);
}


ZTEST(cbor_decode_testA, test_unordered_map8)
{
	uint8_t payload_unordered_map8_1[] = {MAP(2), 0x04, 0x23, 0x01, 0x20, END};
	uint8_t payload_unordered_map8_2[] = {MAP(3), 0x05, 0x24, 0x09, 0x28, 0x03, 0x22, END};
	uint8_t payload_unordered_map8_3[] = {MAP(3), 0x08, 0x27, 0x02, 0x21, 0x06, 0x25, END};

	struct UnorderedMap8 unordered_map8;

	int err = cbor_decode_UnorderedMap8(payload_unordered_map8_1, sizeof(payload_unordered_map8_1), &unordered_map8, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(union2_uint4int_c, unordered_map8.UnorderedMap8_union2_choice);
	zassert_equal(-4, unordered_map8.union2_uint4int);
	zassert_equal(union1_uint1int_c, unordered_map8.UnorderedMap8_union1_choice);
	zassert_equal(-1, unordered_map8.union1_uint1int);
	zassert_equal(false, unordered_map8.UnorderedMap8_union3_present);
	zassert_equal(union3_uint42_c, unordered_map8.UnorderedMap8_union3.UnorderedMap8_union3_choice); // Default value reported

	err = cbor_decode_UnorderedMap8(payload_unordered_map8_2, sizeof(payload_unordered_map8_2), &unordered_map8, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(union2_uint5int_c, unordered_map8.UnorderedMap8_union2_choice);
	zassert_equal(-5, unordered_map8.union2_uint4int);
	zassert_equal(union1_uint3int_c, unordered_map8.UnorderedMap8_union1_choice);
	zassert_equal(-3, unordered_map8.union1_uint1int);
	zassert_equal(true, unordered_map8.UnorderedMap8_union3_present);
	zassert_equal(union3_uint9int_c, unordered_map8.UnorderedMap8_union3.UnorderedMap8_union3_choice);
	zassert_equal(-9, unordered_map8.UnorderedMap8_union3.union3_uint9int);

	err = cbor_decode_UnorderedMap8(payload_unordered_map8_3, sizeof(payload_unordered_map8_3), &unordered_map8, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(union1_uint2int_c, unordered_map8.UnorderedMap8_union1_choice);
	zassert_equal(-2, unordered_map8.union1_uint1int);
	zassert_equal(union2_uint6int_c, unordered_map8.UnorderedMap8_union2_choice);
	zassert_equal(-6, unordered_map8.union2_uint4int);
	zassert_equal(true, unordered_map8.UnorderedMap8_union3_present);
	zassert_equal(union3_uint8int_c, unordered_map8.UnorderedMap8_union3.UnorderedMap8_union3_choice);
	zassert_equal(-8, unordered_map8.UnorderedMap8_union3.union3_uint8int);
}


ZTEST(cbor_decode_testA, test_unordered_map9)
{
	const uint8_t payload_unordered_map9[] = {
		MAP(2),
		0x65, 'm', 'a', 'p', '9', '1',
		0x18, 0x2A,
		0x65, 'm', 'a', 'p', '9', '2',
		0x18, 0x18,
		END
	};

	const uint8_t payload_unordered_map9_inv[] = {
		MAP(1),
		0x65, 'm', 'a', 'p', '9', '1',
		0x61, 0x2A,
		END
	};

	struct UnorderedMap9 unordered_map9;

	int err = cbor_decode_UnorderedMap9(payload_unordered_map9,
			sizeof(payload_unordered_map9), &unordered_map9, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);

	err = cbor_decode_UnorderedMap9(payload_unordered_map9_inv,
			sizeof(payload_unordered_map9_inv), &unordered_map9, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map10)
{
	const uint8_t payload_unordered_map10_1[] = {
		MAP(2),
		0x66, 'm', 'a', 'p', '1', '0', '1',
		0x18, 0x2A,
		0x66, 'm', 'a', 'p', '1', '0', '2',
		0x18, 0x18,
		END
	};

	const uint8_t payload_unordered_map10_2[] = {
		MAP(1),
		0x66, 'm', 'a', 'p', '1', '0', '1',
		0x61, 0x2A,
		END
	};

	const uint8_t payload_unordered_map10_3[] = {
		MAP(2),
		0x66, 'm', 'a', 'p', '1', '0', '2',
		0x18, 0x18,
		0x66, 'm', 'a', 'p', '1', '0', '1',
		0x18, 0x2A,
		END
	};

	struct UnorderedMap10 unordered_map10;

	int err = cbor_decode_UnorderedMap10(payload_unordered_map10_1,
			sizeof(payload_unordered_map10_1), &unordered_map10, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);

	err = cbor_decode_UnorderedMap10(payload_unordered_map10_2,
			sizeof(payload_unordered_map10_2), &unordered_map10, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);

	err = cbor_decode_UnorderedMap10(payload_unordered_map10_3,
			sizeof(payload_unordered_map10_3), &unordered_map10, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map11)
{
	const uint8_t payload_unordered_map11[] = {
		MAP(1),
		0x66, 'm', 'a', 'p', '1', '1', '1',
			MAP(1),
			0x66, 'm', 'a', 'p', '1', '1', '2',
			0x18, 0x2A,
			END
		END
	};

	struct UnorderedMap11 unordered_map11;

	int err = cbor_decode_UnorderedMap11(payload_unordered_map11,
			sizeof(payload_unordered_map11), &unordered_map11, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map12)
{
	const uint8_t payload_unordered_map12[] = {
		MAP(1),
		0x66, 'm', 'a', 'p', '1', '2', '1',
			MAP(2),
			0x01, 0x18, 0x2A,
			0x02, 0x18, 0x18,
			END
		END
	};

	struct UnorderedMap12 unordered_map12;

	int err = cbor_decode_UnorderedMap12(payload_unordered_map12,
			sizeof(payload_unordered_map12), &unordered_map12, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map13)
{
	const uint8_t payload_unordered_map13[] = {
		MAP(1),
		0x66, 'm', 'a', 'p', '1', '3', '1',
			MAP(2),
			0x66, 'm', 'a', 'p', '1', '3', '2',
			0x18, 0x2A,
			0x66, 'm', 'a', 'p', '1', '3', '3',
			0x18, 0x18,
			END
		END
	};

	struct UnorderedMap13 unordered_map13;

	int err = cbor_decode_UnorderedMap13(payload_unordered_map13,
			sizeof(payload_unordered_map13), &unordered_map13, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map14)
{
	const uint8_t payload_unordered_map14_good[] = {
		MAP(2),
		0x01, 0x05,
		0x04, 0xF5,
		END
	};
	const uint8_t payload_unordered_map14_bad[] = {
		MAP(2),
		0x03, 0x61, 'a',
		0x01, 0x05,
		END
	};
	const uint8_t payload_unordered_map14_inv[] = {
		MAP(2),
		0x02, 0x05,
		0x04, 0xF5,
		END
	};

	struct UnorderedMap14 unordered_map14;

	/* map14_bad fails after finding key 1, and map14_good must find it again. */
	int err = cbor_decode_UnorderedMap14(payload_unordered_map14_good,
			sizeof(payload_unordered_map14_good), &unordered_map14, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(UnorderedMap14_union_map14_good_m_c, unordered_map14.UnorderedMap14_union_choice);
	zassert_equal(5, unordered_map14.UnorderedMap14_union_map14_good_m.map14_good_uint1uint);
	zassert_true(unordered_map14.UnorderedMap14_union_map14_good_m.map14_good_uint4bool);

	err = cbor_decode_UnorderedMap14(payload_unordered_map14_bad,
			sizeof(payload_unordered_map14_bad), &unordered_map14, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(UnorderedMap14_union_map14_bad_m_c, unordered_map14.UnorderedMap14_union_choice);
	zassert_equal(1, unordered_map14.UnorderedMap14_union_map14_bad_m_count);
	struct map14_bad *bad = &unordered_map14.UnorderedMap14_union_map14_bad_m[0];

	zassert_equal(union_uint1uint_c, bad->map14_bad_union_choice);
	zassert_equal(5, bad->union_uint1uint);
	zassert_equal(1, bad->map14_bad_uint3tstr.len);
	zassert_mem_equal("a", bad->map14_bad_uint3tstr.value, 1);

	err = cbor_decode_UnorderedMap14(payload_unordered_map14_inv,
			sizeof(payload_unordered_map14_inv), &unordered_map14, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err);
}

ZTEST(cbor_decode_testA, test_unordered_map15)
{
	const uint8_t payload_unordered_map15[] = {
		MAP(2),
		0x01, 0x05,
		0x04, 0xF5,
		END
	};
	const uint8_t payload_unordered_map15_inv[] = {
		MAP(3),
		0x01, 0x05,
		0x03, 0x61, 'a',
		0x04, 0xF5,
		END
	};

	struct UnorderedMap15 unordered_map15;
	struct UnorderedMap16 unordered_map16;

	/* The failed map15_bad iteration finds key 1 before failing on key 3. */
	int err = cbor_decode_UnorderedMap15(payload_unordered_map15,
			sizeof(payload_unordered_map15), &unordered_map15, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(0, unordered_map15.UnorderedMap15_map15_bad_m_count);
	zassert_equal(5, unordered_map15.UnorderedMap15_uint1uint);
	zassert_true(unordered_map15.UnorderedMap15_uint4bool);

	err = cbor_decode_UnorderedMap16(payload_unordered_map15,
			sizeof(payload_unordered_map15), &unordered_map16, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_false(unordered_map16.UnorderedMap16_map15_bad_m_present);
	zassert_equal(5, unordered_map16.UnorderedMap16_uint1uint);
	zassert_true(unordered_map16.UnorderedMap16_uint4bool);

	/* map15_bad takes keys 1 and 3, so 1 => uint is missing. */
	err = cbor_decode_UnorderedMap15(payload_unordered_map15_inv,
			sizeof(payload_unordered_map15_inv), &unordered_map15, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err);

	err = cbor_decode_UnorderedMap16(payload_unordered_map15_inv,
			sizeof(payload_unordered_map15_inv), &unordered_map16, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err);
}

ZTEST(cbor_decode_testA, test_unordered_map17)
{
	const uint8_t payload_unordered_map17_1[] = {
		MAP(2),
		0x01, 0x05,
		0x04, 0xF5,
		END
	};
	const uint8_t payload_unordered_map17_2[] = {
		MAP(4),
		0x02, 0x07,
		0x03, 0x61, 'a',
		0x01, 0x05,
		0x04, 0xF5,
		END
	};
	const uint8_t payload_unordered_map17_inv[] = {
		MAP(3),
		0x01, 0x05,
		0x02, 0x07,
		0x04, 0xF5,
		END
	};

	struct UnorderedMap17 unordered_map17;

	int err = cbor_decode_UnorderedMap17(payload_unordered_map17_1,
			sizeof(payload_unordered_map17_1), &unordered_map17, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(5, unordered_map17.UnorderedMap17_uint1uint);
	zassert_equal(0, unordered_map17.UnorderedMap17_map15_bad_m_count);
	zassert_true(unordered_map17.UnorderedMap17_uint4bool);

	err = cbor_decode_UnorderedMap17(payload_unordered_map17_2,
			sizeof(payload_unordered_map17_2), &unordered_map17, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(5, unordered_map17.UnorderedMap17_uint1uint);
	zassert_equal(1, unordered_map17.UnorderedMap17_map15_bad_m_count);
	struct map15_bad *rep = &unordered_map17.UnorderedMap17_map15_bad_m[0];

	zassert_equal(union_uint2int_c, rep->map15_bad_union_choice);
	zassert_equal(7, rep->union_uint2int);
	zassert_equal(1, rep->map15_bad_uint3tstr.len);
	zassert_mem_equal("a", rep->map15_bad_uint3tstr.value, 1);
	zassert_true(unordered_map17.UnorderedMap17_uint4bool);

	/* The failed map15_bad iteration finds key 2 before failing on key 3, so key 2 must not
	 * be left marked as processed. */
	err = cbor_decode_UnorderedMap17(payload_unordered_map17_inv,
			sizeof(payload_unordered_map17_inv), &unordered_map17, NULL);
	zassert_equal(ZCBOR_ERR_ELEMS_NOT_PROCESSED, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map18)
{
	const uint8_t payload_unordered_map18_1[] = {
		MAP(2),
		0x01, 0x05,
		0x04, 0xF5,
		END
	};
	const uint8_t payload_unordered_map18_2[] = {
		MAP(4),
		0x06, 0x07,
		0x05, 0x08,
		0x01, 0x05,
		0x04, 0xF5,
		END
	};
	const uint8_t payload_unordered_map18_inv[] = {
		MAP(4),
		0x06, 0x07,
		0x01, 0x05,
		0x03, 0x61, 'a',
		0x04, 0xF5,
		END
	};

	struct UnorderedMap18 unordered_map18;

	/* The failed map18_bad iteration finds key 1 before failing on key 3. */
	int err = cbor_decode_UnorderedMap18(payload_unordered_map18_1,
			sizeof(payload_unordered_map18_1), &unordered_map18, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(0, unordered_map18.UnorderedMap18_map18_bad_m_count);
	zassert_equal(5, unordered_map18.UnorderedMap18_uint1uint);
	zassert_true(unordered_map18.UnorderedMap18_uint4bool);

	err = cbor_decode_UnorderedMap18(payload_unordered_map18_2,
			sizeof(payload_unordered_map18_2), &unordered_map18, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(1, unordered_map18.UnorderedMap18_map18_bad_m_count);
	struct map18_bad *rep = &unordered_map18.UnorderedMap18_map18_bad_m[0];

	zassert_equal(union_uint6uint_c, rep->map18_bad_union_choice);
	zassert_equal(7, rep->union_uint6uint);
	zassert_true(rep->map18_bad_uint5uint_present);
	zassert_equal(8, rep->map18_bad_uint5uint);
	zassert_equal(5, unordered_map18.UnorderedMap18_uint1uint);
	zassert_true(unordered_map18.UnorderedMap18_uint4bool);

	/* map18_bad takes keys 6, then 1 and 3, so 1 => uint is missing. */
	err = cbor_decode_UnorderedMap18(payload_unordered_map18_inv,
			sizeof(payload_unordered_map18_inv), &unordered_map18, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err);
}

/* 2*2 1 => 5 has no count member, but must still be found exactly twice. */
ZTEST(cbor_decode_testA, test_unordered_map19)
{
	const uint8_t payload_unordered_map19_1[] = {
		MAP(3),
		0x02, 0x03,
		0x01, 0x05,
		0x01, 0x05,
		END
	};
	const uint8_t payload_unordered_map19_2[] = {
		MAP(3),
		0x01, 0x05,
		0x02, 0x03,
		0x01, 0x05,
		END
	};
	const uint8_t payload_unordered_map19_1_inv[] = {
		MAP(2),
		0x02, 0x03,
		0x01, 0x05,
		END
	};
	const uint8_t payload_unordered_map19_3_inv[] = {
		MAP(4),
		0x01, 0x05,
		0x02, 0x03,
		0x01, 0x05,
		0x01, 0x05,
		END
	};

	struct UnorderedMap19 unordered_map19;

	int err = cbor_decode_UnorderedMap19(payload_unordered_map19_1,
			sizeof(payload_unordered_map19_1), &unordered_map19, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(3, unordered_map19.UnorderedMap19_uint2uint);

	err = cbor_decode_UnorderedMap19(payload_unordered_map19_2,
			sizeof(payload_unordered_map19_2), &unordered_map19, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(3, unordered_map19.UnorderedMap19_uint2uint);

	err = cbor_decode_UnorderedMap19(payload_unordered_map19_1_inv,
			sizeof(payload_unordered_map19_1_inv), &unordered_map19, NULL);
	zassert_equal(ZCBOR_ERR_ITERATIONS, err, "%s %d\n", zcbor_error_str(err), err);

	err = cbor_decode_UnorderedMap19(payload_unordered_map19_3_inv,
			sizeof(payload_unordered_map19_3_inv), &unordered_map19, NULL);
	zassert_equal(ZCBOR_ERR_ELEMS_NOT_PROCESSED, err, "%s %d\n", zcbor_error_str(err), err);
}

ZTEST(cbor_decode_testA, test_unordered_map20)
{
	const uint8_t payload_unordered_map20_1[] = {
		0x40 + STR_LEN(3, 1),
		MAP(1),
		0x01, 0xF6,
		END
	};
	const uint8_t payload_unordered_map20_inv[] = {
		0x40 + STR_LEN(3, 1),
		MAP(1),
		0x01, 0xF5,
		END
	};
	struct zcbor_string unordered_map20;

	int err = cbor_decode_UnorderedMap20(payload_unordered_map20_1,
			sizeof(payload_unordered_map20_1), &unordered_map20, NULL);
	zassert_equal(ZCBOR_SUCCESS, err, "%s %d\n", zcbor_error_str(err), err);
	zassert_equal(&payload_unordered_map20_1[1], unordered_map20.value);
	zassert_equal(sizeof(payload_unordered_map20_1) - 1, unordered_map20.len);

	err = cbor_decode_UnorderedMap20(payload_unordered_map20_inv,
			sizeof(payload_unordered_map20_inv), &unordered_map20, NULL);
	zassert_not_equal(ZCBOR_SUCCESS, err);
}

ZTEST_SUITE(cbor_decode_testA, NULL, NULL, NULL, NULL, NULL);
