# Copyright FuseSoC contributors
# Licensed under the 2-Clause BSD License, see LICENSE for details.
# SPDX-License-Identifier: BSD-2-Clause

import os
import shutil
import subprocess

import pytest
import yaml

from fusesoc.main import fusesoc, parse_args


def file_param(**kwargs):
    return {"datatype": "file", "paramtype": "vlogparam", **kwargs}


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for var in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.setenv(var, str(tmp_path / var.lower()))
    (tmp_path / "first.vmem").write_text("a1b2c3d4\n")
    (tmp_path / "second.vmem").write_text("11111111\n")
    (tmp_path / "tb.v").write_text(
        "module tb;\n"
        '  parameter ROMFILE = "";\n'
        "  reg [31:0] rom [0:0];\n"
        "  initial begin\n"
        "    $readmemh(ROMFILE, rom);\n"
        '    $display("ROM %h", rom[0]);\n'
        "  end\n"
        "endmodule\n"
    )

    def run(parameters, *args, options=("--setup",), files=("tb.v",)):
        core = {
            "name": "::rom:0",
            "filesets": {"rtl": {"files": list(files), "file_type": "verilogSource"}},
            "parameters": parameters,
            "targets": {
                "default": {
                    "flow": "sim",
                    "flow_options": {"tool": "icarus"},
                    "filesets": ["rtl"],
                    "parameters": list(parameters),
                    "toplevel": "tb",
                }
            },
        }
        (tmp_path / "rom.core").write_text("CAPI=2:\n" + yaml.safe_dump(core))
        cmd = ["--cores-root", ".", "run", "--work-root", "work", *options]
        fusesoc(parse_args([*cmd, "::rom:0", *args]))
        edam = yaml.safe_load((tmp_path / "work" / "rom_0.eda.yml").read_text())
        return edam["parameters"]

    return run


@pytest.mark.parametrize(
    "copyto,args,options,expected,content",
    [
        ("boot.vmem", [], ["--setup"], "boot.vmem", "a1b2c3d4\n"),
        (
            "boot.vmem",
            ["--ROMFILE=second.vmem"],
            ["--setup"],
            "boot.vmem",
            "11111111\n",
        ),
        (
            ".",
            ["--ROMFILE=second.vmem"],
            ["--setup", "--no-export"],
            "second.vmem",
            "11111111\n",
        ),
        ("data/rom.vmem", [], ["--setup"], "data/rom.vmem", "a1b2c3d4\n"),
    ],
)
def test_copy_file_parameter(
    project, tmp_path, copyto, args, options, expected, content
):
    params = project(
        {"ROMFILE": file_param(default="first.vmem", copyto=copyto)},
        *args,
        options=options,
    )
    assert params["ROMFILE"] == file_param(default=expected)
    assert (tmp_path / "work" / expected).read_text() == content


def test_file_parameter_without_copy_or_value(project, tmp_path):
    params = project(
        {
            "ROMFILE": file_param(default="", copyto="boot.vmem"),
            "OTHER": file_param(default="first.vmem"),
        }
    )
    assert params["ROMFILE"] == file_param()
    assert params["OTHER"]["default"] == "first.vmem"
    assert not (tmp_path / "work" / "boot.vmem").exists()


@pytest.mark.parametrize(
    "parameters,error",
    [
        ({"A": file_param(default="missing.vmem", copyto="a.vmem")}, "not found"),
        ({"A": file_param(default="first.vmem", copyto="../a.vmem")}, "Invalid copyto"),
        (
            {
                "A": file_param(default="first.vmem", copyto="a.vmem"),
                "B": file_param(default="second.vmem", copyto="a.vmem"),
            },
            "both copy to",
        ),
        ({"A": file_param(default="first.vmem", copyto="copied.v")}, "already uses"),
        (
            {"A": {"datatype": "str", "paramtype": "vlogparam", "copyto": "x"}},
            "requires datatype file",
        ),
    ],
)
def test_copy_file_parameter_errors(project, caplog, parameters, error):
    with pytest.raises(SystemExit):
        project(parameters, files=[{"tb.v": {"copyto": "copied.v"}}])
    assert error in caplog.text


def test_copy_file_parameter_incremental(project, tmp_path):
    # Same size and modification time, different contents.
    for name in ("first.vmem", "second.vmem"):
        os.utime(tmp_path / name, (1000000000, 1000000000))
    params = {"ROMFILE": file_param(default="first.vmem", copyto="boot.vmem")}
    project(params)
    copied = tmp_path / "work" / "boot.vmem"
    project(params, "--ROMFILE=second.vmem")
    assert copied.read_text() == "11111111\n"
    project(params, f"--ROMFILE={copied}")
    assert copied.read_text() == "11111111\n"


@pytest.mark.skipif(
    not (shutil.which("iverilog") and shutil.which("vvp") and shutil.which("make")),
    reason="Icarus Verilog and make are required",
)
def test_copied_file_parameter_after_moving_work_dir(project, tmp_path):
    project(
        {"ROMFILE": file_param(copyto="boot.vmem")},
        "--ROMFILE=first.vmem",
        options=["--build"],
    )
    moved = tmp_path / "moved"
    (tmp_path / "work").rename(moved)
    (tmp_path / "first.vmem").unlink()
    result = subprocess.run(
        ["vvp", "-n", "rom_0"], cwd=moved, check=True, capture_output=True, text=True
    )
    assert "ROM a1b2c3d4" in result.stdout
