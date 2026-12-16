# SPDX-License-Identifier: BSD-2-Clause
# SPDX-FileCopyrightText: FuseSoC contributors

from collections.abc import Mapping
from typing import Any, Generic, Literal

from pydantic import Field, model_validator

from ..flags import Flags
from .common import ExprJson, ExprOrStr, FrozenModel, TextOrExpr


class GenerateInstance(FrozenModel, Generic[ExprOrStr]):
    """An instance of a generator invoked by a target."""

    generator: TextOrExpr[ExprOrStr]
    parameters: Mapping[TextOrExpr[ExprOrStr], ExprJson[ExprOrStr]] = Field(
        default_factory=dict
    )
    position: Literal["first", "prepend", "append", "last"] | None = None


class Hooks(FrozenModel, Generic[ExprOrStr]):
    pre_build: tuple[ExprOrStr, ...] = ()
    post_build: tuple[ExprOrStr, ...] = ()
    pre_run: tuple[ExprOrStr, ...] = ()
    post_run: tuple[ExprOrStr, ...] = ()


class Vpi(FrozenModel, Generic[ExprOrStr]):
    filesets: tuple[ExprOrStr, ...] = ()
    libs: tuple[ExprOrStr, ...] = ()


class Target(FrozenModel, Generic[ExprOrStr]):
    default_tool: str | None = None
    description: str = ""
    flow: TextOrExpr[ExprOrStr] | None = None
    flow_options: Mapping[TextOrExpr[ExprOrStr], ExprJson[ExprOrStr]] = Field(
        default_factory=dict
    )
    tools: Mapping[ExprOrStr, Mapping[TextOrExpr[ExprOrStr], ExprJson[ExprOrStr]]] = (
        Field(default_factory=dict)
    )
    flags: Flags = Field(default_factory=dict)
    hooks: Hooks[ExprOrStr] = Field(default_factory=Hooks)
    toplevel: tuple[ExprOrStr, ...] = ()
    filesets: tuple[ExprOrStr, ...] = ()
    filters: tuple[ExprOrStr, ...] = ()
    parameters: tuple[ExprOrStr, ...] = ()
    vpi: tuple[ExprOrStr, ...] = ()
    generate: tuple[
        ExprOrStr | Mapping[TextOrExpr[ExprOrStr], ExprJson[ExprOrStr]], ...
    ] = ()

    @model_validator(mode="before")
    @staticmethod
    def _normalize(data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if "toplevel" in data and isinstance(data["toplevel"], str):
            data = {**data, "toplevel": (data["toplevel"],)}
        return data
