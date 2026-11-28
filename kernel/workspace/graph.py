from __future__ import annotations

from graphlib import CycleError, TopologicalSorter
from typing import Iterable

from kernel.domain import (
    DependencyCycleError,
    DuplicateError,
    Module,
    NotFoundError,
)


class ModuleGraph:
    """
    Dependency graph of modules, built from each module's `depends_on`.

    The whole graph is validated on construction, so a bad definition fails
    early instead of in the middle of a deployment.

    Args:
    ----------
        modules (Iterable[Module]):
            Raises DuplicateError if two modules share a code, NotFoundError if a
            `depends_on` entry matches no module, DependencyCycleError on a cycle

    Methods:
    ----------
        get (Module):
            e.g. `graph.get("network")`; `ref` is a code or a name, code wins;
            raises NotFoundError
        depend_on (list[Module]):
            e.g. `graph.depend_on("app", transitive=True)`; what `ref` depends on
        depend_by (list[Module]):
            e.g. `graph.depend_by("storage")`; what depends on `ref`
        order (list[Module]):
            e.g. `graph.order(["app"])`; deploy order, dependencies first;
            `with_depend_ons=True` also pulls in everything the refs depend on,
            `False` keeps only the refs but still honours indirect dependencies
        rorder (list[Module]):
            e.g. `graph.rorder(["storage"])`; destroy order, dependents first;
            `with_depend_bys=True` also pulls in everything that depends on the refs

    `order` returns deploy order, dependencies first; `rorder` is its reverse.

    """

    def __init__(
        self,
        modules: Iterable[Module],
    ):
        self._modules: dict[str, Module] = {}
        for _module in modules:
            if _module.code in self._modules:
                _msg: str = f"Duplicate module code '{_module.code}'"
                raise DuplicateError(_msg)
            self._modules[_module.code] = _module

        # code -> codes it depends on (forward edges)
        self._depend_ons: dict[str, set[str]] = {_c: set() for _c in self._modules}

        # code -> codes that depend on it (reverse edges)
        self._depend_bys: dict[str, set[str]] = {_c: set() for _c in self._modules}

        # Build the dependency graph by resolving each module's dependencies
        for _code, _module in self._modules.items():
            for _ref in _module.depends_on:
                _dep: str = self._resolve(_ref, owner=_code)
                self._depend_ons[_code].add(_dep)
                self._depend_bys[_dep].add(_code)

        self._rank: dict[str, int] = self._rank_modules()

    def _resolve(
        self,
        ref: str,
        owner: str | None = None,
    ) -> str:
        """
        Turn a code or name into a module code; code wins.

        """
        if ref in self._modules:
            return ref
        for _code, _module in self._modules.items():
            if _module.name == ref:
                return _code
        # If we reach here the module was not found by code or name
        if owner is not None:
            _msg: str = f"Module '{owner}' depends on unknown module '{ref}'"
        else:
            _msg: str = f"Module not found: '{ref}'"
        raise NotFoundError(_msg)

    def _rank_modules(self) -> dict[str, int]:
        """
        Number every module so that each one comes after all it depends on.

        """
        # Sorted inserts keep the order stable between runs
        _sorter: TopologicalSorter = TopologicalSorter()
        for _code in sorted(self._depend_ons):
            _dep: set[str] = self._depend_ons[_code]
            _sorter.add(_code, *sorted(_dep))
        try:
            _order: list[str] = list(_sorter.static_order())
        except CycleError as e:
            _msg: str = f"Module dependency cycle: {' -> '.join(e.args[1])}"
            raise DependencyCycleError(_msg) from e
        # Assign a rank to each module
        _result: dict[str, int] = {}
        for _idx, _code in enumerate(_order):
            _result[_code] = _idx
        return _result

    def _reach(
        self,
        code: str,
        edges: dict[str, set[str]],
    ) -> set[str]:
        """
        Every code reachable from `code` by following `edges`, `code` itself excluded.

        """
        _seen: set[str] = set()
        _todo: list[str] = list(edges[code])
        while _todo:
            _next: str = _todo.pop()
            if _next not in _seen:
                _seen.add(_next)
                _todo.extend(edges[_next])
        return _seen

    def _sorted(
        self,
        codes: Iterable[str],
    ) -> list[Module]:
        """
        Modules for `codes`, deduplicated and sorted by deploy rank.

        """
        _result: list[Module] = []
        for _c in sorted(set(codes), key=self._rank.__getitem__):
            _result.append(self._modules[_c])
        return _result

    def get(
        self,
        ref: str,
    ) -> Module:
        """
        Look up a module by code or name.

        """
        _resolved: str = self._resolve(ref)
        return self._modules[_resolved]

    def depend_on(
        self,
        ref: str,
        transitive: bool = False,
    ) -> list[Module]:
        """
        Modules `ref` depends on; `transitive` includes dependencies of dependencies.

        Args:
        ----------
            ref : str
                The reference code or name of the module.
            transitive : bool, optional
                Whether to include transitive dependencies, by default False.

        Returns:
        ----------
            list[Module]
                The list of modules that `ref` depends on, optionally including transitive dependencies.

        """
        _code: str = self._resolve(ref)
        if transitive:
            _reached: set[str] = self._reach(
                code=_code,
                edges=self._depend_ons,
            )
            return self._sorted(_reached)
        return self._sorted(self._depend_ons[_code])

    def depend_by(
        self,
        ref: str,
        transitive: bool = False,
    ) -> list[Module]:
        """
        Modules that depend on `ref`; `transitive` includes dependents of dependents.

        Args:
        ----------
            ref : str
                The reference code or name of the module.
            transitive : bool, optional
                Whether to include transitive dependents, by default False.

        Returns:
        ----------
            list[Module]
                The list of modules that depend on `ref`, optionally including transitive dependents.

        """
        _code: str = self._resolve(ref)
        if transitive:
            _reached: set[str] = self._reach(
                code=_code,
                edges=self._depend_bys,
            )
            return self._sorted(_reached)
        return self._sorted(self._depend_bys[_code])

    def order(
        self,
        refs: Iterable[str],
        with_depend_ons: bool = True,
    ) -> list[Module]:
        """
        Deploy order for `refs`, dependencies first.

        Sorting any subset by the global rank keeps indirect dependencies in order
        too, even when the modules between them are not selected.

        Args:
        ----------
            refs : Iterable[str]
                The references of the modules to order.
            with_depend_ons : bool, optional
                Whether to include dependencies in the order, by default True.

        Returns:
        ----------
            list[Module]
                The list of modules in deploy order, with dependencies first.

        """
        _selected: set[str] = set()
        for _ref in refs:
            _resolved: str = self._resolve(_ref)
            _selected.add(_resolved)
        if with_depend_ons:
            for _code in list(_selected):
                _selected |= self._reach(_code, self._depend_ons)
        return self._sorted(_selected)

    def rorder(
        self,
        refs: Iterable[str],
        with_depend_bys: bool = True,
    ) -> list[Module]:
        """
        Destroy order for `refs`, dependents first.

        A module can only be destroyed after everything that depends on it,
        so this is the reverse of the deploy order.

        Args:
        ----------
            refs : Iterable[str]
                The references of the modules to destroy.
            with_depend_bys : bool, optional
                Whether to include modules that depend on `refs`, by default True.

        Returns:
        ----------
            list[Module]
                The list of modules in destroy order, with dependents first.

        """
        _selected: set[str] = set()
        for _ref in refs:
            _resolved: str = self._resolve(_ref)
            _selected.add(_resolved)
        if with_depend_bys:
            for _code in list(_selected):
                _selected |= self._reach(_code, self._depend_bys)
        return list(reversed(self._sorted(_selected)))
