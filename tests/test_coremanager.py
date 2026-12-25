# Copyright FuseSoC contributors
# Licensed under the 2-Clause BSD License, see LICENSE for details.
# SPDX-License-Identifier: BSD-2-Clause

import pytest


def test_deptree(tmp_path):
    import os

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    tests_dir = os.path.dirname(__file__)
    deptree_cores_dir = os.path.join(tests_dir, "capi2_cores", "deptree")
    lib = Library("deptree", deptree_cores_dir)

    cm = CoreManager(Config())
    cm.add_library(lib, [])

    root_core = cm.get_core(Vlnv("::deptree-root"))

    # This is an array of (child, parent) core name tuples and
    # is used for checking that the flattened list of core
    # names is consistent with the dependencies.
    dependencies = (
        # Dependencies of the root core
        ("::deptree-child3:0", "::deptree-root:0"),
        ("::deptree-child2:0", "::deptree-root:0"),
        ("::deptree-child1:0", "::deptree-root:0"),
        ("::deptree-child-a:0", "::deptree-root:0"),
        # Dependencies of child1 core
        ("::deptree-child3:0", "::deptree-child1:0"),
        # Dependencies of child-a core
        ("::deptree-child4:0", "::deptree-child-a:0"),
    )

    # The ordered files that we expect from each core.
    expected_core_files = {
        "::deptree-child3:0": (
            "child3-fs1-f1.sv",
            "child3-fs1-f2.sv",
        ),
        "::deptree-child2:0": (
            "child2-fs1-f1.sv",
            "child2-fs1-f2.sv",
        ),
        "::deptree-child1:0": (
            "child1-fs1-f1.sv",
            "child1-fs1-f2.sv",
        ),
        "::deptree-child4:0": ("child4.sv",),
        "::deptree-child-a:0": (
            # Files from filesets are always included before any
            # files from generators with "position: append".
            # This is because generated files are often dependent on files
            # that are not generated, and it convenient to be able to
            # include them in the same core.
            # However, for peculiar cases when non-generated files actually depend on generated, "position: prepend" is also available
            "child-a2.sv",
            "generated-child-a-prepend.sv",
            "generated-child-a.sv",
            "generated-child-a-append.sv",
        ),
        "::deptree-root:0": (
            "root-fs1-f1.sv",
            "root-fs1-f2.sv",
            "root-fs2-f1.sv",
            "root-fs2-f2.sv",
        ),
    }

    # Use Edalizer to get the files.
    # This is necessary because we need to run generators.
    work_root = str(tmp_path / "work")
    os.mkdir(work_root)
    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        work_root=work_root,
        core_manager=cm,
    )
    edam = edalizer.run()

    # Check dependency tree (after running all generators)
    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    all_core_names = set()
    for child, parent in dependencies:
        assert child in deps_names
        assert parent in deps_names
        all_core_names.add(child)
        all_core_names.add(parent)
    # Confirm that we don't have any extra or missing core names.
    assert all_core_names == set(deps_names)
    # Make sure there are no repeats in deps_names
    assert len(all_core_names) == len(deps_names)

    # Now work out what order we expect to get the filenames.
    # The order of filenames within each core in deterministic.
    # Each fileset in order. Followed by each generator in order.
    # The order between the cores is taken the above `dep_names`.
    expected_filenames = []
    # A generator-created core with "position: first"
    expected_filenames.append("generated-child-a-first.sv")
    for dep_name in deps_names:
        expected_filenames += list(expected_core_files[dep_name])
    # A generator-created core with "position: last"
    expected_filenames.append("generated-child-a-last.sv")

    edalized_filenames = [os.path.basename(f["name"]) for f in edam["files"]]

    assert edalized_filenames == expected_filenames


def test_copyto():
    import os
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    work_root = tempfile.mkdtemp(prefix="copyto_")

    core_dir = os.path.join(os.path.dirname(__file__), "cores", "misc", "copytocore")
    lib = Library("misc", core_dir)

    cm = CoreManager(Config())
    cm.add_library(lib, [])

    core = cm.get_core(Vlnv("::copytocore"))

    edalizer = Edalizer(
        toplevel=core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
        export_root=None,
        system_name=None,
    )
    edam = edalizer.run()
    edalizer.export()

    assert edam["files"] == [
        {
            "file_type": "user",
            "core": "::copytocore:0",
            "name": "copied.file",
        },
        {
            "file_type": "tclSource",
            "core": "::copytocore:0",
            "name": "subdir/another.file",
        },
        {
            "file_type": "tclSource",
            "core": "::copytocore:0",
            "name": "copytodot",
        },
    ]
    assert os.path.exists(os.path.join(work_root, "copied.file"))
    assert os.path.exists(os.path.join(work_root, "subdir", "another.file"))
    assert os.path.exists(os.path.join(work_root, "copytodot"))


@pytest.mark.network
def test_export():
    import os
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    export_root = os.path.join(build_root, "exported_files")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "cores")

    cm = CoreManager(Config())
    cm.add_library(Library("cores", core_dir), [])

    core = cm.get_core(Vlnv("::wb_intercon"))

    edalizer = Edalizer(
        toplevel=core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
        export_root=export_root,
        system_name=None,
    )
    edalizer.run()
    edalizer.export()

    for f in [
        "wb_intercon_1.0/dummy_icarus.v",
        "wb_intercon_1.0/bench/wb_mux_tb.v",
        "wb_intercon_1.0/bench/wb_upsizer_tb.v",
        "wb_intercon_1.0/bench/wb_intercon_tb.v",
        "wb_intercon_1.0/bench/wb_arbiter_tb.v",
        "wb_intercon_1.0/rtl/verilog/wb_data_resize.v",
        "wb_intercon_1.0/rtl/verilog/wb_mux.v",
        "wb_intercon_1.0/rtl/verilog/wb_arbiter.v",
        "wb_intercon_1.0/rtl/verilog/wb_upsizer.v",
    ]:
        assert os.path.isfile(os.path.join(export_root, f))


def test_override(caplog):
    import logging
    import os

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    core_base_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "override")
    cm = CoreManager(Config())
    with caplog.at_level(logging.WARNING):
        cm.add_library(Library("1", os.path.join(core_base_dir, "1")), [])
    assert caplog.text == ""

    with caplog.at_level(logging.WARNING):
        cm.add_library(Library("2", os.path.join(core_base_dir, "2")), [])
    assert "Replacing ::basic:0 in" in caplog.text

    core = cm.get_core(Vlnv("::basic"))
    assert core.core_root.endswith("2")


def test_override_equal_version(caplog):
    import logging
    import os

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    # ::equal:1.0 in library 1 and ::equal:1.0.0 in library 2 are the same
    # version to the solver, so the latter replaces the former
    core_base_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "override")
    cm = CoreManager(Config())
    cm.add_library(Library("1", os.path.join(core_base_dir, "1")), [])
    with caplog.at_level(logging.WARNING):
        cm.add_library(Library("2", os.path.join(core_base_dir, "2")), [])
    assert "Replacing ::equal:1.0 in" in caplog.text

    assert [name for name in cm.get_cores() if name.startswith("::equal:")] == [
        "::equal:1.0.0"
    ]
    for name in ["::equal:1.0", "::equal:1.0.0"]:
        core = cm.get_core(Vlnv(name))
        assert str(core.name) == "::equal:1.0.0"
        assert core.core_root.endswith("2")

    # A mapping core is found by an equal version too
    with pytest.raises(RuntimeError, match="wasn't found"):
        cm.db.mapping_set(["::equal:1.0-dev"])
    cm.db.mapping_set(["::equal:1.0"])
    assert dict(cm.db._mapping) == {"::x": "::basic"}


@pytest.mark.parametrize(
    "dependency, expected",
    [
        ("::x", "::x:2022.02"),
        (">=::x:2020.05", "::x:2022.02"),
        ("<::x:2022.01", "::x:2021.10"),
        ("=::x:2022.01", "::x:2022.01"),
        ("=::x:2022.1", "::x:2022.01"),
        ("^::x:2020.05", "::x:2020.11"),
        ("~::x:2022.01", "::x:2022.01"),
    ],
)
def test_solve_leading_zeros(tmp_path, dependency, expected):
    """A version with leading zeros is ordered by its numbers.

    Regression test for https://github.com/olofk/fusesoc/issues/565.
    """
    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    for version in ["2020.05", "2020.11", "2021.10", "2022.01", "2022.02"]:
        (tmp_path / f"{version}.core").write_text(f"CAPI=2:\nname: ::x:{version}\n")
    (tmp_path / "top.core").write_text(
        "CAPI=2:\n"
        "name: ::top:0\n"
        "filesets:\n"
        f"  rtl: {{depend: ['{dependency}']}}\n"
        "targets:\n"
        "  default: {filesets: [rtl]}\n"
    )

    cm = CoreManager(Config())
    cm.add_library(Library("versions", str(tmp_path)), [])

    deps = cm.get_depends(Vlnv("::top:0"), {})
    assert [str(c.name) for c in deps] == [expected, "::top:0"]


@pytest.mark.parametrize(
    "versions, dependency, expected",
    [
        (["2022.02a", "2022.10a"], "<::x:2022.11", "2022.10a"),
        (["2022.02a", "2022.10a"], ">=::x:2020.01a", "2022.10a"),
        (["1.0.0_r09", "1.0.0_r10"], "<=::x:1.0.0", "1.0.0_r10"),
        (["2022.02_beta"], "<::x:2022.10_beta", "2022.02_beta"),
        # They are below every version without such a suffix
        (["2025.06", "2025.06a"], ">=::x:2025.04", "2025.06"),
        (["2025.04", "2025.06a"], "::x", "2025.04"),
        (["2025.04", "2025.06a"], "=::x:2025.06a", "2025.06a"),
    ],
)
def test_solve_leading_zeros_with_suffix(tmp_path, versions, dependency, expected):
    """The solver compares versions with these suffixes as text, so they need
    their leading zeros."""
    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    for version in versions:
        (tmp_path / f"{version}.core").write_text(f"CAPI=2:\nname: ::x:{version}\n")

    cm = CoreManager(Config())
    cm.add_library(Library("versions", str(tmp_path)), [])

    assert cm.db.find(Vlnv(dependency)).name.version == expected


def test_override_leading_zeros(tmp_path, caplog):
    """Versions that differ only in leading zeros are the same version, so a
    core replaces the other and is found by both."""
    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    cm = CoreManager(Config())
    for library, version in [("1", "2022.2"), ("2", "2022.02")]:
        library_dir = tmp_path / library
        library_dir.mkdir()
        (library_dir / "x.core").write_text(
            f"CAPI=2:\nname: ::x:{version}\nmapping: {{'::y': '::z'}}\n"
        )
        cm.add_library(Library(library, str(library_dir)), [])
    assert "Replacing ::x:2022.2 in" in caplog.text

    assert list(cm.get_cores()) == ["::x:2022.02"]
    for name in ["::x:2022.2", "::x:2022.02"]:
        assert str(cm.get_core(Vlnv(name)).name) == "::x:2022.02"

    cm.db.mapping_set(["::x:2022.2"])
    assert dict(cm.db._mapping) == {"::y": "::z"}


def test_virtual():
    import os
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "virtual")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])

    test_vectors = {
        "::top_impl1": ["::impl1:0", "::user:0", "::top_impl1:0"],
        "::top_impl2": ["::impl2:0", "::user:0", "::top_impl2:0"],
    }
    for top_vlnv, expected_deps in test_vectors.items():
        root_core = cm.get_core(Vlnv(top_vlnv))

        edalizer = Edalizer(
            toplevel=root_core.name,
            flags=flags,
            core_manager=cm,
            work_root=work_root,
        )
        edalizer.run()

        deps = cm.get_depends(root_core.name, {})
        deps_names = [str(c) for c in deps]

        assert deps_names == expected_deps


def test_virtual_conflict():
    """
    Test virtual core selection when there are more than one selected implementation.
    This shall result in a conflict of cores.
    """
    import os
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager, DependencyError
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "virtual")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])

    root_core = cm.get_core(Vlnv("::top_conflict"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )
    with pytest.raises(DependencyError) as _:
        edalizer.run()


def test_virtual_non_deterministic_virtual(caplog):
    """
    Test virtual core selection when there are no selected implementations.
    This shall result in a warning that the virtual core selection is non-deteministic.
    """
    import logging
    import os
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "virtual")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])

    root_core = cm.get_core(Vlnv("::top_non_deterministic"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )
    edalizer.run()

    with caplog.at_level(logging.WARNING):
        edalizer.run()
    assert "Non-deterministic selection of virtual core" in caplog.text

    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    for dependency in deps_names:
        assert dependency in [
            "::impl1:0",
            "::impl2:0",
            "::user:0",
            "::top_non_deterministic:0",
        ]


def test_mapping_success_cases():
    from pathlib import Path

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    core_dir = Path(__file__).parent / "capi2_cores" / "mapping"

    top = "test_mapping:t:top"
    top_vlnv = Vlnv(top)

    for mappings, expected_deps in (
        (
            [],
            {
                "test_mapping:t:top:0",
                "test_mapping:l:a:0",
                "test_mapping:l:b:0",
                "test_mapping:l:c:0",
            },
        ),
        (
            [top],
            {
                "test_mapping:t:top:0",
                "test_mapping:l:f:0",
                "test_mapping:l:b:0",
                "test_mapping:l:c:0",
            },
        ),
        (
            ["test_mapping:l:d"],
            {
                "test_mapping:t:top:0",
                "test_mapping:l:a:0",
                "test_mapping:l:d:0",
                "test_mapping:l:e:0",
            },
        ),
        (
            [top, "test_mapping:l:d"],
            {
                "test_mapping:t:top:0",
                "test_mapping:l:f:0",
                "test_mapping:l:d:0",
                "test_mapping:l:e:0",
            },
        ),
        (
            ["test_mapping:l:c"],
            {
                "test_mapping:t:top:0",
                "test_mapping:l:a:0",
                "test_mapping:l:b:0",
            },
        ),
    ):
        cm = CoreManager(Config())
        cm.add_library(Library("mapping_test", core_dir), [])

        cm.db.mapping_set(mappings)

        actual_deps = {str(c) for c in cm.get_depends(top_vlnv, {})}

        assert expected_deps == actual_deps


def test_mapping_failure_cases():
    from pathlib import Path

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library

    core_dir = Path(__file__).parent / "capi2_cores" / "mapping"

    for mappings in (
        ["test_mapping:m:non_existent"],
        ["test_mapping:m:map_vers"],
        ["test_mapping:m:map_rec"],
        ["test_mapping:t:top", "test_mapping:l:c"],
        ["test_mapping:t:top", "test_mapping:t:top"],
    ):
        cm = CoreManager(Config())
        cm.add_library(Library("mapping_test", core_dir), [])

        with pytest.raises(RuntimeError):
            cm.db.mapping_set(mappings)


def test_lockfile(caplog):
    """
    Test core selection with a core pinned by a lock file
    """
    import logging
    import os
    import pathlib
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "dependencies")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])
    cm.db.load_lockfile(
        pathlib.Path(__file__).parent / "lockfiles" / "dependencies.lock.yml", True
    )

    root_core = cm.get_core(Vlnv("::dependencies-top"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )

    with caplog.at_level(logging.WARNING):
        edalizer.run()

    assert caplog.records == []

    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    for dependency in deps_names:
        assert dependency in [
            "::used:1.1",
            "::dependencies-top:0",
        ]


def test_lockfile_partial_warning(caplog):
    """
    Test core selection with a core pinned by a lock file
    """
    import logging
    import os
    import pathlib
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "dependencies")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])
    cm.db.load_lockfile(
        pathlib.Path(__file__).parent / "lockfiles" / "dependencies-partial.lock.yml",
        True,
    )

    root_core = cm.get_core(Vlnv("::dependencies-top"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )

    with caplog.at_level(logging.WARNING):
        edalizer.run()

    assert "Using lock file with partial list of cores" in caplog.text

    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    for dependency in deps_names:
        assert dependency in [
            "::used:1.1",
            "::dependencies-top:0",
        ]


def test_lockfile_version_warning(caplog):
    """
    Test core selection with a core pinned by a lock file, warning if version is out of scope
    """
    import logging
    import os
    import pathlib
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "dependencies")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])
    cm.db.load_lockfile(
        pathlib.Path(__file__).parent
        / "lockfiles"
        / "dependencies-partial-1.0.lock.yml",
        True,
    )

    root_core = cm.get_core(Vlnv("::dependencies-top"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )

    with caplog.at_level(logging.WARNING):
        edalizer.run()

    assert "Failed to pin" in caplog.text

    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    for dependency in deps_names:
        assert dependency in [
            "::used:1.1",
            "::dependencies-top:0",
        ]


def test_lockfile_no_file(caplog):
    """
    Test core selection with a core pinned by a lock file
    """
    import logging
    import os
    import pathlib
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "dependencies")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])
    filepath = pathlib.Path(__file__).parent / "lockfiles" / "missing.lock.yml"
    cm.db.load_lockfile(filepath, True)

    root_core = cm.get_core(Vlnv("::dependencies-top"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )

    with caplog.at_level(logging.WARNING):
        edalizer.run()

    assert f"Lockfile {filepath} not found" in caplog.text
    assert not filepath.exists()

    if filepath.exists():
        filepath.unlink()

    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    for dependency in deps_names:
        assert dependency in [
            "::used:1.1",
            "::dependencies-top:0",
        ]


def test_lockfile_no_file_create(caplog):
    """
    Test core selection with a core pinned by a lock file
    """
    import logging
    import os
    import pathlib
    import tempfile

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.edalizer import Edalizer
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    flags = {"tool": "icarus"}

    build_root = tempfile.mkdtemp(prefix="export_")
    work_root = os.path.join(build_root, "work")

    core_dir = os.path.join(os.path.dirname(__file__), "capi2_cores", "dependencies")

    cm = CoreManager(Config())
    cm.add_library(Library("virtual", core_dir), [])
    filepath = pathlib.Path(__file__).parent / "lockfiles" / "created.lock.yml"
    cm.db.load_lockfile(filepath, False)

    root_core = cm.get_core(Vlnv("::dependencies-top"))

    edalizer = Edalizer(
        toplevel=root_core.name,
        flags=flags,
        core_manager=cm,
        work_root=work_root,
    )

    with caplog.at_level(logging.WARNING):
        edalizer.run()

    assert f"Lockfile {filepath} not found" in caplog.text
    assert filepath.exists()

    if filepath.exists():
        filepath.unlink()

    deps = cm.get_depends(root_core.name, {})
    deps_names = [str(c) for c in deps]

    for dependency in deps_names:
        assert dependency in [
            "::used:1.1",
            "::dependencies-top:0",
        ]


def test_find_cores_records_parse_errors(tmp_path):
    """A malformed .core file should be recorded on ``parse_errors`` so callers
    can surface it later instead of having the warning silently scroll off
    screen.

    Regression test for https://github.com/olofk/fusesoc/issues/761.
    """
    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library

    (tmp_path / "broken.core").write_text(
        "CAPI=2:\n"
        "name: ::broken:0\n"
        "filesets:\n"
        "  fs:\n"
        "    files: not_an_array\n"
        "targets:\n"
        "  default:\n"
        "    filesets: [fs]\n"
    )
    (tmp_path / "good.core").write_text(
        "CAPI=2:\nname: ::good:0\ntargets:\n  default: {}\n"
    )

    cm = CoreManager(Config())
    cm.add_library(Library("broken-test", str(tmp_path)), [])

    # The valid core is still discoverable.
    cores = {str(c) for c in cm.get_cores()}
    assert "::good:0" in cores
    assert "::broken:0" not in cores

    # The broken core is recorded so a "core not found" caller can surface it.
    assert len(cm.parse_errors) == 1
    bad_file, msg = cm.parse_errors[0]
    assert bad_file.endswith("broken.core")
    assert "must be array" in msg


@pytest.mark.parametrize(
    "version, refused",
    [
        ("3.2.0-dev", True),
        ("1.0.0-rc1-r1", True),
        ("v1.0", True),
        ("1..0", True),
        ("1.0.", True),
        ("3.2.0.dev", False),
        ("1.0.0rc1-r2", False),
        ("1.0_beta", False),
    ],
)
def test_find_cores_skips_unreadable_version(tmp_path, version, refused):
    """A library core whose version the solver cannot read is skipped, so it
    no longer hangs or crashes every solve. A short name keeps the solve
    without the fix from backtracking for minutes.

    Regression test for https://github.com/olofk/fusesoc/issues/716.
    """
    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    (tmp_path / "base.core").write_text(f"CAPI=2:\nname: ::x:{version}\n")
    (tmp_path / "good.core").write_text("CAPI=2:\nname: ::good:0\n")

    cm = CoreManager(Config())
    cm.add_library(Library("versions", str(tmp_path)), [])

    assert [str(c.name) for c in cm.db.solve(Vlnv("::good:0"), {})] == ["::good:0"]
    assert len(cm.parse_errors) == refused
    if refused:
        assert "the solver cannot read version" in cm.parse_errors[0][1]


# The solver reads the parts joined with '_', so a '.' next to a ':' is read
@pytest.mark.parametrize(
    "name, refused",
    [
        ("::abcdefghijklmnopqrstuvwxyz.:1.0", True),
        ("::.abc:1.0", True),
        ("a:b:c..d:1.0", True),
        ("a..b:c:d:1.0", True),
        ("a.:b:c:1.0", False),
        ("a:b:.c:1.0", False),
        ("::x-.y:1.0", False),
    ],
)
def test_find_cores_skips_unreadable_name(tmp_path, name, refused):
    """A library core whose name the solver cannot read is skipped. The
    solver used to hang on it in every solve, as its parser backtracks
    exponentially over a long core name, or crash on a short one.
    """
    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    (tmp_path / "base.core").write_text(f"CAPI=2:\nname: {name}\n")
    (tmp_path / "good.core").write_text("CAPI=2:\nname: ::good:0\n")

    cm = CoreManager(Config())
    cm.add_library(Library("names", str(tmp_path)), [])

    assert [str(c.name) for c in cm.db.solve(Vlnv("::good:0"), {})] == ["::good:0"]
    assert len(cm.parse_errors) == refused
    if refused:
        assert "the solver cannot read core name" in cm.parse_errors[0][1]


@pytest.mark.parametrize("bad_first", [True, False], ids=["bad_first", "bad_second"])
def test_solve_skips_core_with_unreadable_depends(tmp_path, bad_first, caplog):
    """
    A core whose dependencies can't be read should be left out of the solve.
    """

    import logging

    from fusesoc.capi2.coreparser import Core2Parser
    from fusesoc.core import Core
    from fusesoc.coremanager import CoreDB, DependencyError
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    def write_core(name, body):
        core_file = tmp_path / (name + ".core")
        core_file.write_text("CAPI=2:\n" + body)
        return Core(Core2Parser(), str(core_file), str(tmp_path))

    # 'bad' names a fileset that doesn't exist, so get_depends() raises an exception.
    bad = write_core(
        "bad",
        "name: ::bad:0\n"
        "targets:\n"
        "  default:\n"
        "    filesets: [no_such_fileset]\n",
    )
    good = write_core(
        "good",
        "name: ::good:0\n"
        "filesets:\n"
        "  rtl:\n"
        '    depend: ["::dep:0"]\n'
        "targets:\n"
        "  default:\n"
        "    filesets: [rtl]\n",
    )
    dep = write_core("dep", "name: ::dep:0\n")

    db = CoreDB()
    lib = Library("test", str(tmp_path))
    for core in (bad, good, dep) if bad_first else (good, bad, dep):
        db.add(core, lib)

    # The broken core is reported, and the cores around it still solve.
    with caplog.at_level(logging.WARNING):
        resolved = [str(c.name) for c in db.solve(Vlnv("::good:0"), {})]
    assert resolved == ["::dep:0", "::good:0"]
    assert "Ignoring ::bad:0" in caplog.text

    # ...and the broken core is excluded rather than quietly inheriting the
    # dependencies of whichever core happened to precede it.
    with pytest.raises(DependencyError):
        db.solve(Vlnv("::bad:0"), {})


def test_virtual_conflict_with_conditional_virtual(tmp_path):
    """
    Flag-conditional ``virtual`` entries should be able to conflicts.
    """

    from fusesoc.capi2.coreparser import Core2Parser
    from fusesoc.core import Core
    from fusesoc.coremanager import CoreDB, DependencyError
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    def write_core(name, body):
        core_file = tmp_path / (name + ".core")
        core_file.write_text("CAPI=2:\n" + body)
        return Core(Core2Parser(), str(core_file), str(tmp_path))

    db = CoreDB()
    lib = Library("test", str(tmp_path))
    for name in ("impl_a", "impl_b"):
        db.add(
            write_core(name, f'name: ::{name}:0\nvirtual:\n  - "impl ? (::virt:0)"\n'),
            lib,
        )
    db.add(
        write_core(
            "top",
            "name: ::top:0\n"
            "filesets:\n"
            "  rtl:\n"
            '    depend: ["::impl_a:0", "::impl_b:0"]\n'
            "targets:\n"
            "  default:\n"
            "    filesets: [rtl]\n",
        ),
        lib,
    )

    # Without the flag neither core provides the virtual VLNV, so both may be
    # selected together.
    assert len(db.solve(Vlnv("::top:0"), {})) == 3

    # With the flag both provide ::virt:0, so requiring both is unsatisfiable.
    with pytest.raises(DependencyError):
        db.solve(Vlnv("::top:0"), {"impl": True})


def _conflict_db(tmp_path, top_depends, mid_depends=None):
    """A CoreDB with ::b at 1.0, 1.2.5 and 1.3.0 and ::top:0 depending on
    top_depends. Given mid_depends, ::top:0 also depends on ::mid:0, which
    depends on mid_depends."""
    import json

    from fusesoc.capi2.coreparser import Core2Parser
    from fusesoc.core import Core
    from fusesoc.coremanager import CoreDB
    from fusesoc.librarymanager import Library

    def write_core(name, depends=()):
        core_file = tmp_path / (name.replace(":", "_") + ".core")
        core_file.write_text(
            f"CAPI=2:\nname: {name}\n"
            f"filesets:\n  rtl:\n    depend: {json.dumps(list(depends))}\n"
            "targets:\n  default:\n    filesets: [rtl]\n"
        )
        return Core(Core2Parser(), str(core_file), str(tmp_path))

    cores = [write_core(f"::b:{version}") for version in ("1.0", "1.2.5", "1.3.0")]
    if mid_depends is not None:
        cores.append(write_core("::mid:0", mid_depends))
        top_depends = top_depends + ["::mid:0"]
    cores.append(write_core("::top:0", top_depends))

    db = CoreDB()
    lib = Library("test", str(tmp_path))
    for core in cores:
        db.add(core, lib)
    return db


@pytest.mark.parametrize(
    "conflict, mid_depends, expected",
    [
        # A conflict never pulls a core in...
        ("!::b", None, []),
        # ...and makes the solve fail when another core does
        ("!::b", ["::b"], None),
        # A range keeps out only the versions in it
        ("!~::b:1.2", ["<::b:1.2"], ["::b:1.0"]),
        ("!~::b:1.2", ["::b:1.2.5"], None),
        ("!~::b:1.2", ["::b"], ["::b:1.3.0"]),
        ("!>=::b:1.2", ["::b"], ["::b:1.0"]),
    ],
)
def test_depend_conflict(tmp_path, conflict, mid_depends, expected):
    """A ! dependency keeps the versions it names out of the solve."""
    from fusesoc.coremanager import DependencyError
    from fusesoc.vlnv import Vlnv

    db = _conflict_db(tmp_path, [conflict], mid_depends)
    if expected is None:
        with pytest.raises(DependencyError):
            db.solve(Vlnv("::top:0"), {})
    else:
        resolved = [str(c.name) for c in db.solve(Vlnv("::top:0"), {})]
        assert [name for name in resolved if name.startswith("::b:")] == expected


def test_depend_conflict_twice(tmp_path, caplog):
    """The solver can't combine two conflicts with one core, so a core that
    has them is left out of the solve."""
    import logging

    from fusesoc.coremanager import DependencyError
    from fusesoc.vlnv import Vlnv

    db = _conflict_db(tmp_path, ["!<::b:1.2", "!>::b:1.3"])
    with caplog.at_level(logging.WARNING), pytest.raises(DependencyError):
        db.solve(Vlnv("::top:0"), {})
    assert "More than one conflict ('!') with ::b" in caplog.text


def test_depend_conflict_repeated(tmp_path):
    """Filesets often repeat a dependency, so an identical second conflict is
    not refused."""
    from fusesoc.vlnv import Vlnv

    db = _conflict_db(tmp_path, ["!>=::b:1.2", "!>=::b:1.2"], ["::b"])
    resolved = [str(c.name) for c in db.solve(Vlnv("::top:0"), {})]
    assert [name for name in resolved if name.startswith("::b:")] == ["::b:1.0"]


def test_depend_conflict_not_pinned_by_lockfile(tmp_path):
    """A lock file pins dependencies, not conflicts: pinning !<::b:1.3 to the
    locked ::b:1.0 would let ::b:1.2.5 through."""
    from fusesoc.coremanager import DependencyError
    from fusesoc.vlnv import Vlnv

    db = _conflict_db(tmp_path, ["!<::b:1.3"], ["~::b:1.2"])
    lockfile = tmp_path / "fusesoc.lock.yml"
    lockfile.write_text('cores:\n  - name: "::b:1.0"\n')
    db.load_lockfile(lockfile, True)
    with pytest.raises(DependencyError):
        db.solve(Vlnv("::top:0"), {})


def test_depend_conflict_mapped(tmp_path):
    """A mapping applies to a conflict like to any dependency: with ::c
    mapped to ::b, !::c keeps ::b out."""
    from fusesoc.capi2.coreparser import Core2Parser
    from fusesoc.core import Core
    from fusesoc.coremanager import DependencyError
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    db = _conflict_db(tmp_path, ["!::c"], ["::b"])
    map_file = tmp_path / "map.core"
    map_file.write_text('CAPI=2:\nname: ::map:0\nmapping:\n  "::c": "::b"\n')
    db.add(
        Core(Core2Parser(), str(map_file), str(tmp_path)),
        Library("test", str(tmp_path)),
    )
    db.mapping_set(["::map:0"])
    with pytest.raises(DependencyError):
        db.solve(Vlnv("::top:0"), {})


def test_depend_conflict_with_virtual_conflict():
    """A virtual conflict keeps out every version of its package. A ! on the
    same package must not narrow it, since the solver ANDs the two, but a
    second ! is still refused."""
    from fusesoc.coremanager import CoreDB
    from fusesoc.vlnv import Vlnv

    db = CoreDB()
    assert db._parse_conflicts({"b"}, [Vlnv("!>=::b:1.3")]) == "b"
    with pytest.raises(SyntaxError, match="More than one conflict"):
        db._parse_conflicts({"b"}, [Vlnv("!<::b:1.2"), Vlnv("!>::b:1.3")])


@pytest.mark.parametrize(
    "depends,expected",
    [
        # Constraints on the versioned virtual of impl_a (1.2)
        (["::versioned:1.2"], ["::impl_a:1.0"]),
        (["=::versioned:1.2"], ["::impl_a:1.0"]),
        ([">=::versioned:1.1", "<::versioned:2"], ["::impl_a:1.0"]),
        (["<::versioned:1.3"], ["::impl_a:1.0"]),
        (["~::versioned:1.2"], ["::impl_a:1.0"]),
        (["^::versioned:1.0"], ["::impl_a:1.0"]),
        (["::versioned:1.1"], None),
        ([">::versioned:2.1"], None),
        (["<::versioned:1.2"], None),
        # Two providers of the same virtual: the version picks between them
        (["::versioned:2.1"], ["::impl_b:2.0"]),
        ([">=::versioned:2"], ["::impl_b:2.0"]),
        ([">=::versioned:3"], None),
        # The version of a core is not the version of its virtual
        (["::versioned:1.0"], None),
        (["::versioned:2.0"], None),
        # A virtual that declares no version is not matched against its
        # versions, but is matched as before
        (["::unversioned"], ["::impl_u:1.0"]),
        ([">=::unversioned:1.0"], ["::impl_u:1.0"]),
        # Both providers of one virtual in the same tree conflict
        (["::impl_a:1.0", "::impl_b:2.0"], None),
    ],
)
def test_virtual_version(tmp_path, depends, expected):
    """A versioned virtual is matched with its own version, not the version of
    the core that provides it."""
    import json
    import os

    from fusesoc.config import Config
    from fusesoc.coremanager import CoreManager, DependencyError
    from fusesoc.librarymanager import Library
    from fusesoc.vlnv import Vlnv

    (tmp_path / "top.core").write_text(
        "CAPI=2:\n"
        "name: ::top:0\n"
        "filesets:\n"
        "  rtl:\n"
        f"    depend: {json.dumps(depends)}\n"
        "targets:\n"
        "  default:\n"
        "    filesets: [rtl]\n"
    )
    cm = CoreManager(Config())
    cm.add_library(
        Library(
            "virtual_version",
            os.path.join(os.path.dirname(__file__), "capi2_cores", "virtual_version"),
        ),
        [],
    )
    cm.add_library(Library("top", str(tmp_path)), [])

    if expected is None:
        with pytest.raises(DependencyError):
            cm.get_depends(Vlnv("::top:0"), {})
    else:
        deps = [str(c) for c in cm.get_depends(Vlnv("::top:0"), {})]
        assert deps == expected + ["::top:0"]
