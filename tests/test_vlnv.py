# Copyright FuseSoC contributors
# Licensed under the 2-Clause BSD License, see LICENSE for details.
# SPDX-License-Identifier: BSD-2-Clause

import pytest

from fusesoc.vlnv import Vlnv, compare_relation


def vlnv_tuple(vlnv):
    return (vlnv.vendor, vlnv.library, vlnv.name, vlnv.version, vlnv.revision)


# VLNV tests without revision
def test_full_vlnv():
    assert vlnv_tuple(Vlnv("librecores.org:peripherals:uart16550:1.5")) == (
        "librecores.org",
        "peripherals",
        "uart16550",
        "1.5",
        0,
    )


def test_full_vlnv_no_version():
    assert vlnv_tuple(Vlnv("librecores.org:peripherals:uart16550")) == (
        "librecores.org",
        "peripherals",
        "uart16550",
        "0",
        0,
    )


def test_name_only_vlnv():
    assert vlnv_tuple(Vlnv("::uart16550")) == ("", "", "uart16550", "0", 0)
    assert vlnv_tuple(Vlnv("::uart16550:")) == ("", "", "uart16550", "0", 0)


def test_name_version_vlnv():
    assert vlnv_tuple(Vlnv("::uart16550:1.5")) == ("", "", "uart16550", "1.5", 0)


# VLNV tests with revision
def test_full_vlnv_revision():
    assert vlnv_tuple(Vlnv("librecores.org:peripherals:uart16550:1.5-r5")) == (
        "librecores.org",
        "peripherals",
        "uart16550",
        "1.5",
        5,
    )


def test_name_only_vlnv_revision():
    assert vlnv_tuple(Vlnv("::uart16550")) == ("", "", "uart16550", "0", 0)
    assert vlnv_tuple(Vlnv("::uart16550:")) == ("", "", "uart16550", "0", 0)


# Tests for legacy naming scheme
def test_name_version_legacy():
    assert vlnv_tuple(Vlnv("uart16550-1.5")) == ("", "", "uart16550", "1.5", 0)


def test_name_with_dash_version_legacy():
    assert vlnv_tuple(Vlnv("wb-axi-1.5")) == ("", "", "wb-axi", "1.5", 0)


def test_name_only_legacy():
    assert vlnv_tuple(Vlnv("uart16550")) == ("", "", "uart16550", "0", 0)


def test_name_with_dash_only_legacy():
    assert vlnv_tuple(Vlnv("wb-axi")) == ("", "", "wb-axi", "0", 0)


def test_name_version_revision_legacy():
    assert vlnv_tuple(Vlnv("uart16550-1.5-r2")) == ("", "", "uart16550", "1.5", 2)


def test_name_revision_legacy():
    assert vlnv_tuple(Vlnv("uart16550-r2")) == ("", "", "uart16550", "0", 2)


# Reject names containing characters that downstream parsers cannot handle.
# Regression tests for https://github.com/olofk/fusesoc/issues/749
@pytest.mark.parametrize(
    "bad_name",
    [
        "a/b",
        "::a/b",
        "vend/or:lib:name",
        "::a b:0",
        "::na\tme",
        "foo*:lib:name:0",
    ],
)
def test_vlnv_rejects_illegal_chars(bad_name):
    with pytest.raises(SyntaxError, match="Illegal character"):
        Vlnv(bad_name)


@pytest.mark.parametrize(
    "dependency, lower, upper",
    [
        ("^::x:1.2.3", "::x:1.2.3", "::x:2.0.0.dev0"),
        # Before 1.0, ^ keeps the left-most non-zero number
        ("^::x:0.2.3", "::x:0.2.3", "::x:0.3.0.dev0"),
        ("^::x:0.0.3", "::x:0.0.3", "::x:0.0.4.dev0"),
        ("^::x:0.0", "::x:0.0", "::x:0.1.dev0"),
        ("^::x:0", "::x:0", "::x:1.dev0"),
        ("~::x:1.2.3", "::x:1.2.3", "::x:1.3.0.dev0"),
        ("~::x:1.2", "::x:1.2", "::x:1.3.dev0"),
        # With no minor number, ~ allows minor updates
        ("~::x:1", "::x:1", "::x:2.dev0"),
        # The upper bound has no revision: 2.0.0-r0 is outside the range too
        ("^::x:1.2.3-r1", "::x:1.2.3-r1", "::x:2.0.0.dev0"),
        ("~::x:1.2.3-r2", "::x:1.2.3-r2", "::x:1.3.0.dev0"),
        # A pre-release keeps its lower bound, the upper bound uses the numbers
        ("^::x:1.0.0rc1", "::x:1.0.0rc1", "::x:2.0.0.dev0"),
        ("^::x:0.2rc1-r1", "::x:0.2rc1-r1", "::x:0.3.dev0"),
        ("~::x:1.2b3", "::x:1.2b3", "::x:1.3.dev0"),
        # So do .postN and .devN, alone or after a pre-release
        ("^::x:1.0.0.post1", "::x:1.0.0.post1", "::x:2.0.0.dev0"),
        ("~::x:1.2.dev3", "::x:1.2.dev3", "::x:1.3.dev0"),
        ("^::x:0.2a1.dev2", "::x:0.2a1.dev2", "::x:0.3.dev0"),
        # Leading zeros do not count: 01.2 is 1.2 and 2022.02 is 2022.2
        ("^::x:01.2", "::x:01.2", "::x:2.0.dev0"),
        ("~::x:2022.02", "::x:2022.02", "::x:2022.3.dev0"),
    ],
)
def test_vlnv_range(dependency, lower, upper):
    low, high = Vlnv(dependency).simpleVLNVs()
    assert (low.relation, str(low)) == (">=", lower)
    assert (high.relation, str(high)) == ("<", upper)


@pytest.mark.parametrize("dependency", ["^::x:v1.0", "~::x:rc1"])
def test_vlnv_range_needs_numbers(dependency):
    with pytest.raises(SyntaxError, match="requires a version that starts with"):
        Vlnv(dependency)


# Versions the solver orders below every release
@pytest.mark.parametrize("dependency", ["^::x:1.0.0alpha1", "~::x:1.2RC1"])
def test_vlnv_range_refuses_low_sorting_versions(dependency):
    with pytest.raises(SyntaxError, match="would include older versions"):
        Vlnv(dependency)


def test_vlnv_range_refuses_unreadable_versions():
    with pytest.raises(SyntaxError, match="the solver cannot read version"):
        Vlnv("^::x:1.0.0-rc1")


# The lowest version for a set of numbers and the spellings above it
@pytest.mark.parametrize(
    "dependency", ["^::x:1.0.0.dev0", "~::x:1.0c1", "^::x:1.0.0.post1-r2"]
)
def test_vlnv_range_accepts_solver_versions(dependency):
    assert len(Vlnv(dependency).simpleVLNVs()) == 2


def test_vlnv_rejects_bare_conflict():
    with pytest.raises(SyntaxError, match="Core name is empty"):
        Vlnv("!")


@pytest.mark.parametrize(
    "dependency, relation, version",
    [
        ("!::x", ">=", "0"),
        ("!x", ">=", "0"),
        ("!::x:1.2", "==", "1.2"),
        ("!=::x:1.2", "==", "1.2"),
        ("!>=::x:1.2", ">=", "1.2"),
        ("!~::x:1.2", "~", "1.2"),
    ],
)
def test_vlnv_conflict(dependency, relation, version):
    vlnv = Vlnv(dependency)
    assert vlnv.conflict
    assert (vlnv.relation, vlnv.vln_str(), vlnv.version) == (relation, "::x", version)


@pytest.mark.parametrize(
    "version, solver_version",
    [
        ("2022.02", "2022.2-0"),
        ("2022.02-r1", "2022.2-1"),
        ("01.002.0003", "1.2.3-0"),
        ("1.0rc01", "1.0rc1-0"),
        # Zeros that are the number, or inside or at the end of one, stay
        ("0", "0-0"),
        ("1.00", "1.0-0"),
        ("10.100.2005", "10.100.2005-0"),
        # The solver compares these as text, where 02a is below 10a
        ("2022.02a", "2022.02a-0"),
        ("1.0.0_r09-r1", "1.0.0_r09-1"),
        ("1.0.0-rc01", "1.0.0-rc01-0"),
    ],
)
def test_vlnv_solver_version(version, solver_version):
    vlnv = Vlnv(f"::x:{version}")
    assert vlnv.solver_version() == solver_version
    # The name keeps the version as written
    assert str(vlnv) == f"::x:{version}"


def test_compare_relation_leading_zeros():
    version_2022_02 = Vlnv("::x:2022.02")
    assert compare_relation(version_2022_02, ">", Vlnv("::x:2021.10"))
    assert compare_relation(version_2022_02, "<", Vlnv("::x:2022.10"))
    assert compare_relation(version_2022_02, "==", Vlnv("::x:2022.2"))


def test_vlvn_compare_relation():
    version_1_3 = Vlnv(":peripherals:uart16550:1.3.1")
    version_1_4 = Vlnv(":peripherals:uart16550:1.4.2")
    version_1_5 = Vlnv(":peripherals:uart16550:1.5.1")
    version_2_0 = Vlnv(":peripherals:uart16550:2.0.1")

    assert compare_relation(version_1_4, "==", version_1_4)
    assert not compare_relation(
        version_1_4, "==", Vlnv("other:peripherals:uart16550:1.4.2")
    )
    assert not compare_relation(version_1_4, "==", Vlnv(":other:uart16550:1.4.2"))
    assert not compare_relation(version_1_4, "==", Vlnv(":peripherals:other:1.4.2"))
    assert not compare_relation(version_1_4, "==", version_1_3)
    assert not compare_relation(version_1_4, "==", version_1_5)
    assert not compare_relation(version_1_4, "==", version_2_0)

    assert compare_relation(version_1_4, ">", version_1_3)
    assert not compare_relation(version_1_4, ">", version_1_4)
    assert not compare_relation(version_1_4, ">", version_1_5)
    assert not compare_relation(version_1_4, ">", version_2_0)

    assert compare_relation(version_1_4, ">=", version_1_3)
    assert compare_relation(version_1_4, ">=", version_1_4)
    assert not compare_relation(version_1_4, ">=", version_1_5)
    assert not compare_relation(version_1_4, ">=", version_2_0)

    assert not compare_relation(version_1_4, "<", version_1_3)
    assert not compare_relation(version_1_4, "<", version_1_4)
    assert compare_relation(version_1_4, "<", version_1_5)
    assert compare_relation(version_1_4, "<", version_2_0)

    assert not compare_relation(version_1_4, "<=", version_1_3)
    assert compare_relation(version_1_4, "<=", version_1_4)
    assert compare_relation(version_1_4, "<=", version_1_5)
    assert compare_relation(version_1_4, "<=", version_2_0)

    # A range starts at the second VLNV's version, like the other relations
    assert not compare_relation(version_1_3, "^", version_1_4)
    assert compare_relation(version_1_4, "^", version_1_4)
    assert compare_relation(version_1_5, "^", version_1_4)
    assert not compare_relation(version_2_0, "^", version_1_4)

    assert not compare_relation(version_1_3, "~", version_1_4)
    assert compare_relation(version_1_4, "~", version_1_4)
    assert compare_relation(Vlnv(":peripherals:uart16550:1.4.9"), "~", version_1_4)
    assert not compare_relation(version_1_5, "~", version_1_4)
    assert not compare_relation(version_2_0, "~", version_1_4)

    # The next version's pre-releases are outside the range, the ones
    # inside it are not
    assert not compare_relation(
        Vlnv(":peripherals:uart16550:2.0.0rc1"), "^", version_1_4
    )
    assert compare_relation(Vlnv(":peripherals:uart16550:1.5.0a1"), "^", version_1_4)
    assert not compare_relation(
        Vlnv(":peripherals:uart16550:1.5.0a1"), "~", version_1_4
    )


def test_vlnv_revision_equality_and_ordering():
    r0 = Vlnv("::foo:1.0")
    r1 = Vlnv("::foo:1.0-r1")
    r1_dup = Vlnv("::foo:1.0-r1")

    assert r0 != r1
    assert r1 == r1_dup
    assert hash(r1) == hash(r1_dup)
    assert r0 < r1
    assert not (r1 < r0)
    assert len({r0, r1, r1_dup}) == 2
