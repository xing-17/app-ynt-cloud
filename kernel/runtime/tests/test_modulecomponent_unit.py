from __future__ import annotations

from kernel.runtime import ModuleComponent


class _Vpc(ModuleComponent):
    def __init__(self, overlay, upstream):
        super().__init__(overlay, upstream)
        self.export("vpc/main/id", "v-1")
        self.export("vpc/main/cidr", "10.0.0.0/16")


class TestModuleComponent:
    def test_keeps_overlay_and_upstream(self):
        _overlay, _upstream = object(), object()
        component = ModuleComponent(_overlay, _upstream)
        assert component.overlay is _overlay
        assert component.upstream is _upstream

    def test_outputs_start_empty(self):
        assert ModuleComponent(None, None).outputs == {}

    def test_export_stores_key_as_is(self):
        component = ModuleComponent(None, None)
        component.export("vpc/main/id", "v-1")
        assert component.outputs == {"vpc/main/id": "v-1"}

    def test_export_same_key_overwrites(self):
        component = ModuleComponent(None, None)
        component.export("a", 1)
        component.export("a", 2)
        assert component.outputs == {"a": 2}

    def test_outputs_is_a_copy(self):
        component = ModuleComponent(None, None)
        component.export("a", 1)
        component.outputs["b"] = 2
        assert component.outputs == {"a": 1}

    def test_instances_do_not_share_outputs(self):
        _first, _second = ModuleComponent(None, None), ModuleComponent(None, None)
        _first.export("a", 1)
        assert _second.outputs == {}

    def test_subclass_exports_in_init(self):
        component = _Vpc(None, None)
        assert component.outputs == {
            "vpc/main/id": "v-1",
            "vpc/main/cidr": "10.0.0.0/16",
        }
