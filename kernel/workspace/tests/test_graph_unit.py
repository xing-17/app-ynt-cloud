from __future__ import annotations

import pytest

from kernel.domain import DependencyCycleError, DuplicateError, Module, NotFoundError
from kernel.workspace.graph import ModuleGraph


def _m(code: str, *depends_on: str, name: str | None = None) -> Module:
    return Module(name=name or code, code=code, depends_on=list(depends_on))


def _codes(modules: list[Module]) -> list[str]:
    return [_m.code for _m in modules]


@pytest.fixture
def graph() -> ModuleGraph:
    # storage <- gateway <- app; solo is unrelated
    return ModuleGraph([_m("app", "gateway"), _m("gateway", "storage"), _m("storage"), _m("solo")])


class TestConstruction:
    def test_empty_graph_is_valid(self):
        assert ModuleGraph([]).order([]) == []

    def test_duplicate_code_raises(self):
        with pytest.raises(DuplicateError, match="'a'"):
            ModuleGraph([_m("a"), _m("a", name="other")])

    def test_unknown_dependency_raises_with_context(self):
        with pytest.raises(NotFoundError, match="'a' depends on unknown module 'ghost'"):
            ModuleGraph([_m("a", "ghost")])

    def test_cycle_raises(self):
        with pytest.raises(DependencyCycleError, match="cycle"):
            ModuleGraph([_m("a", "b"), _m("b", "a")])

    def test_self_dependency_raises(self):
        with pytest.raises(DependencyCycleError):
            ModuleGraph([_m("a", "a")])

    def test_accepts_any_iterable(self):
        assert ModuleGraph(iter([_m("a")])).get("a").code == "a"


class TestGet:
    def test_by_code(self, graph):
        assert graph.get("gateway").code == "gateway"

    def test_by_name(self):
        assert ModuleGraph([_m("net", name="network")]).get("network").code == "net"

    def test_code_wins_over_another_modules_name(self):
        graph = ModuleGraph([_m("x", name="network"), _m("network", name="other")])
        assert graph.get("network").code == "network"

    def test_unknown_raises(self, graph):
        with pytest.raises(NotFoundError):
            graph.get("nope")

    def test_dependency_can_be_referenced_by_name(self):
        graph = ModuleGraph([_m("net", name="network"), _m("app", "network")])
        assert _codes(graph.depend_on("app")) == ["net"]


class TestDependOn:
    def test_direct_only_by_default(self, graph):
        assert _codes(graph.depend_on("app")) == ["gateway"]

    def test_transitive_is_in_deploy_order(self, graph):
        assert _codes(graph.depend_on("app", transitive=True)) == ["storage", "gateway"]

    def test_none(self, graph):
        assert graph.depend_on("solo", transitive=True) == []

    def test_unknown_ref_raises(self, graph):
        with pytest.raises(NotFoundError):
            graph.depend_on("nope")


class TestDependBy:
    def test_direct_only_by_default(self, graph):
        assert _codes(graph.depend_by("storage")) == ["gateway"]

    def test_transitive_is_in_deploy_order(self, graph):
        assert _codes(graph.depend_by("storage", transitive=True)) == ["gateway", "app"]

    def test_none(self, graph):
        assert graph.depend_by("app", transitive=True) == []

    def test_diamond_is_deduplicated(self):
        graph = ModuleGraph([_m("a"), _m("b", "a"), _m("c", "a"), _m("d", "b", "c")])
        assert _codes(graph.depend_on("d", transitive=True)) == ["a", "b", "c"]
        assert _codes(graph.depend_by("a", transitive=True)) == ["b", "c", "d"]


class TestOrder:
    def test_pulls_in_dependencies_first(self, graph):
        assert _codes(graph.order(["app"])) == ["storage", "gateway", "app"]

    def test_without_deps_keeps_requested_but_honours_indirect_order(self, graph):
        assert _codes(graph.order(["app", "storage"], with_depend_ons=False)) == ["storage", "app"]

    def test_accepts_codes_and_names_and_dedupes(self):
        graph = ModuleGraph([_m("net", name="network"), _m("app", "net")])
        assert _codes(graph.order(["network", "net", "app"])) == ["net", "app"]

    def test_unrelated_module_alone(self, graph):
        assert _codes(graph.order(["solo"])) == ["solo"]

    def test_unknown_ref_raises(self, graph):
        with pytest.raises(NotFoundError):
            graph.order(["nope"])

    def test_is_stable_between_calls(self, graph):
        assert _codes(graph.order(["app", "solo"])) == _codes(graph.order(["solo", "app"]))


class TestRorder:
    def test_pulls_in_dependents_first(self, graph):
        assert _codes(graph.rorder(["storage"])) == ["app", "gateway", "storage"]

    def test_does_not_pull_in_dependencies(self, graph):
        assert _codes(graph.rorder(["gateway"])) == ["app", "gateway"]

    def test_without_dependents_keeps_requested_in_reverse_order(self, graph):
        assert _codes(graph.rorder(["storage", "app"], with_depend_bys=False)) == ["app", "storage"]

    def test_is_the_reverse_of_order_for_the_same_selection(self, graph):
        _refs = ["app", "gateway", "storage"]
        assert _codes(graph.rorder(_refs)) == _codes(graph.order(_refs))[::-1]

    def test_accepts_names_and_dedupes(self):
        graph = ModuleGraph([_m("net", name="network"), _m("app", "net")])
        assert _codes(graph.rorder(["network", "net"])) == ["app", "net"]

    def test_unrelated_module_alone(self, graph):
        assert _codes(graph.rorder(["solo"])) == ["solo"]

    def test_unknown_ref_raises(self, graph):
        with pytest.raises(NotFoundError):
            graph.rorder(["nope"])
