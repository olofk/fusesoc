# SPDX-License-Identifier: BSD-2-Clause
# SPDX-FileCopyrightText: FuseSoC contributors

from collections.abc import Mapping
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import Self

from ..exprs import Expr


class FrozenModel(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="allow",
    )

    def __or__(self, other: Self) -> Self:
        """This allows easy editing of FrozenModels.

        Instead of having to construct a FrozenModel by specifying
        the value for each field in a constructor. One can just 'or' it
        with just the fields they would like updating.
        `|=` can also be used without modifying the original object.

        Example::
          new = old | Frozen(new_field=42)
        """
        return self.model_copy(
            update={name: getattr(other, name) for name in other.model_fields_set}
        )


ExprOrStr = TypeVar("ExprOrStr", str, Expr)


APPEND_SUFFIX = "_append"


def fold_append_lists(data: Any) -> Any:
    """Return `data` with every `<key>_append` list added to the `<key>` list.

    This applies at any depth, so it also covers free-form mappings such as
    tool options, flow options and generator parameters. An `_append` key whose
    value or base is not a list is left as it is. `data` is not modified: YAML
    aliases can make several places share one list.
    """
    if isinstance(data, list):
        return [fold_append_lists(item) for item in data]
    if not isinstance(data, dict):
        return data
    folded = {key: fold_append_lists(value) for key, value in data.items()}
    # YAML can produce non-string keys (`on:` is a bool): leave them to pydantic
    for key in [k for k in folded if isinstance(k, str) and k.endswith(APPEND_SUFFIX)]:
        base_key = key.removesuffix(APPEND_SUFFIX)
        base = folded.get(base_key, [])
        if isinstance(folded[key], list) and isinstance(base, list):
            folded[base_key] = base + folded.pop(key)
    return folded


class License(FrozenModel):
    name: str
    text: str


class Generator(FrozenModel):
    """Definition of a generator that other cores can invoke."""

    command: str
    interpreter: str | None = None
    cache_type: Literal["none", "input", "generator"] | None = None
    file_input_parameters: str | None = None
    description: str | None = None
    usage: str | None = None


class Parameter(FrozenModel, Generic[ExprOrStr]):
    datatype: Literal["bool", "file", "int", "real", "str"]
    paramtype: ExprOrStr
    default: bool | str | int | float | None = None
    description: str | None = None
    scope: str | None = None  # backwards-compat, unused


class Script(FrozenModel, Generic[ExprOrStr]):
    env: Mapping[str, str] = Field(default_factory=dict)
    cmd: tuple[ExprOrStr, ...] = ()
    filesets: tuple[ExprOrStr, ...] = ()
