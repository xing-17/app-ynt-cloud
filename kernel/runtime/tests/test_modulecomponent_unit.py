from __future__ import annotations

from typing import ClassVar

import pulumi
import pytest

from kernel.runtime import ModuleComponent


class _Mocks(pulumi.runtime.Mocks):
    def new_resource(self, args: pulumi.runtime.MockResourceArgs):
        return [f"{args.name}_id", args.inputs]

    def call(self, args: pulumi.runtime.MockCallArgs):
        return {}


class _Bare(ModuleComponent):
    type_token: ClassVar[str] = "ynt:test:Bare"


class _Vpc(ModuleComponent):
    type_token: ClassVar[str] = "ynt:network:Vpc"

    def __init__(self, context, upstream, name=None, opts=None):
        super().__init__(context, upstream, name=name, opts=opts)
        self.export("vpc/main/id", "v-1")
        self.export("vpc/main/cidr", "10.0.0.0/16")


@pytest.fixture(autouse=True)
def _pulumi_mocks():
    pulumi.runtime.set_mocks(_Mocks(), project="test", stack="test", preview=False)


class TestModuleComponent:
    def test_keeps_context_and_upstream(self):
        _context, _upstream = object(), object()
        _component = _Bare(_context, _upstream)
        assert _component.context is _context
        assert _component.upstream is _upstream

    def test_type_token_is_required(self):
        with pytest.raises(AttributeError, match="type_token"):
            ModuleComponent(None, None)

    def test_registers_with_type_token(self):
        assert _Vpc(None, None)._type == "ynt:network:Vpc"

    def test_name_defaults_to_lowercase_class_name(self):
        assert _Vpc(None, None)._name == "_vpc"

    def test_explicit_name_is_kept(self):
        assert _Vpc(None, None, name="main")._name == "main"

    def test_outputs_start_empty(self):
        assert _Bare(None, None).outputs == {}

    def test_export_stores_key_as_is(self):
        _component = _Bare(None, None)
        _component.export("vpc/main/id", "v-1")
        assert _component.outputs == {"vpc/main/id": "v-1"}

    def test_export_same_key_overwrites(self):
        _component = _Bare(None, None)
        _component.export("a", 1)
        _component.export("a", 2)
        assert _component.outputs == {"a": 2}

    def test_outputs_is_a_copy(self):
        _component = _Bare(None, None)
        _component.export("a", 1)
        _component.outputs["b"] = 2
        assert _component.outputs == {"a": 1}

    def test_instances_do_not_share_outputs(self):
        _first, _second = _Bare(None, None), _Bare(None, None)
        _first.export("a", 1)
        assert _second.outputs == {}

    def test_subclass_exports_in_init(self):
        assert _Vpc(None, None).outputs == {
            "vpc/main/id": "v-1",
            "vpc/main/cidr": "10.0.0.0/16",
        }

    def test_seal_registers_the_exported_outputs(self, monkeypatch):
        _registered: list = []
        monkeypatch.setattr(
            ModuleComponent,
            "register_outputs",
            lambda self, outputs: _registered.append(dict(outputs)),
        )
        _component = _Vpc(None, None)
        _component.seal()
        assert _registered == [_component.outputs]

    def test_child_opts_has_the_component_as_parent(self):
        _component = _Bare(None, None)
        assert _component.child_opts.parent is _component

    def test_component_can_be_nested_under_a_parent(self):
        _parent = _Bare(None, None, name="parent")
        _child = _Bare(None, None, name="child", opts=pulumi.ResourceOptions(parent=_parent))
        assert _child.child_opts.parent is _child
