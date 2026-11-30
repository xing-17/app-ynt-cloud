from __future__ import annotations

from typing import NamedTuple

import pulumi


class StackCoord(NamedTuple):
    """
    Coordinates of one stack: where it is deployed and what is deployed there.

    `platform` and `account` give the environment, `module` the thing deployed in it.
    The three together identify exactly one stack, `<platform>-<account>-<module>-stack`,
    and `StackProgram` turns them into the module's `ModuleContext`. `organization`,
    `stack_name` and `project` are not coordinates; they are read from the Pulumi runtime,
    and `StackProgram` rejects a `stack_name` or `project` that differs from the derived one.

    Immutable. Every entry (Pulumi, another CLI, CI) only has to produce one of these;
    everything after is shared.

    Args:
    ----------
        platform (str):
            Platform code
        account (str):
            Account code
        module (str):
            Module code
        organization (str):
            Organization of the backend, e.g. `organization` on a DIY backend
        stack_name (str):
            Name of the stack Pulumi is running; only compared with the one the context
            derives, never parsed for coordinates
        project (str):
            Name of the Pulumi project running; only compared with `Module.project`

    Methods:
    ----------
        from_pulumi (StackCoord):
            e.g. `StackCoord.from_pulumi("network")`; inside a Pulumi program, `platform` and
            `account` come from stack config (`pulumi config set platform ynt`),
            the rest from the Pulumi runtime; `module` is passed in, since a Pulumi
            project name is not a module code; raises if a config key is missing

    """

    platform: str
    account: str
    module: str
    organization: str
    stack_name: str
    project: str

    @classmethod
    def from_pulumi(
        cls,
        module: str,
    ) -> StackCoord:
        _config = pulumi.Config()
        return cls(
            platform=_config.require("platform"),
            account=_config.require("account"),
            module=module,
            organization=pulumi.get_organization(),
            stack_name=pulumi.get_stack(),
            project=pulumi.get_project(),
        )
