from __future__ import annotations

import subprocess
import sys
from itertools import chain
from operator import itemgetter
from typing import TYPE_CHECKING

from astToolkit import DOT, Be, Grab, IfThis, Make, NodeChanger, NodeTourist, Then
from astToolkit.filesystem import parseLogicalPath2astModule, write_astModule
from humpy_cytoolz import compose
from hunterMakesPy import PackageSettings

if TYPE_CHECKING:
    import ast
    from pathlib import Path

    from hunterMakesPy import identifierDotAttribute


def getLookupStatement(astModule: ast.Module) -> dict[str, ast.stmt]:
    lookupStatement: dict[str, ast.stmt] = {}
    NodeTourist(
        IfThis.isAllOf(IfThis.isAnyOf(Be.AsyncFunctionDef, Be.ClassDef, Be.FunctionDef), astModule.body.__contains__),
        Then.updateKeyValueIn(DOT.name, Then.extractIt, lookupStatement),
    ).visit(astModule)
    NodeTourist(
        IfThis.isAllOf(Be.AnnAssign.targetIs(Be.Name), astModule.body.__contains__),
        Then.updateKeyValueIn(compose(DOT.id, DOT.target), Then.extractIt, lookupStatement),
    ).visit(astModule)
    NodeTourist(
        IfThis.isAllOf(IfThis.isAssignAndTargets0Is(Be.Name), astModule.body.__contains__),
        Then.updateKeyValueIn(compose(DOT.id, itemgetter(0), DOT.targets), Then.extractIt, lookupStatement),
    ).visit(astModule)
    return lookupStatement


def getBoxOfStatement(astModule: ast.Module, boxOfIdentifier: list[str]) -> list[ast.stmt]:
    lookupStatement: dict[str, ast.stmt] = getLookupStatement(astModule)
    boxOfStatement: set[ast.stmt] = set()
    boxOfStatementNew: set[ast.stmt] = set(map(lookupStatement.__getitem__, boxOfIdentifier))
    while boxOfStatementNew:
        boxOfStatement.update(boxOfStatementNew)
        boxOfName: list[str] = []
        NodeTourist(Be.Name, Grab.idAttribute(Then.appendTo(boxOfName))).visit(Make.Module(list(boxOfStatementNew)))
        boxOfStatementNew = set(map(lookupStatement.__getitem__, lookupStatement.keys() & boxOfName)) - boxOfStatement
    return list(filter(IfThis.isAnyOf(Be.Import, Be.ImportFrom, boxOfStatement.__contains__), astModule.body))


def replaceImportFrom(astModule: ast.Module, logicalPathImport: identifierDotAttribute) -> ast.Module:
    findImportFrom = Be.ImportFrom.moduleIs(IfThis.isIdentifier(logicalPathImport))

    boxOfIdentifier: list[str] = []
    NodeTourist(findImportFrom, NodeTourist(Be.alias, Grab.nameAttribute(Then.appendTo(boxOfIdentifier))).visit).visit(
        astModule
    )

    boxOfLogicalPath: list[identifierDotAttribute] = []
    NodeTourist(
        Be.ImportFrom.namesIs(Be.at(0, Be.alias.nameIs(boxOfIdentifier.__contains__))),
        Grab.moduleAttribute(Then.appendTo(boxOfLogicalPath)),
    ).visit(parseLogicalPath2astModule(logicalPathImport))

    astModuleImport: ast.Module = Make.Module(
        list(chain.from_iterable(map(DOT.body, map(parseLogicalPath2astModule, dict.fromkeys(boxOfLogicalPath)))))
    )
    NodeChanger(findImportFrom, Then.replaceWith(getBoxOfStatement(astModuleImport, boxOfIdentifier))).visit(astModule)
    return astModule


def writeLessThanZero(
    logicalPath: identifierDotAttribute, logicalPathImport: identifierDotAttribute, filestemAppend: str
) -> Path:
    identifierPackage, *boxOfIdentifier = (logicalPath + filestemAppend).split(".")
    settingsPackage = PackageSettings(identifierPackage=identifierPackage)
    pathFilename: Path = write_astModule(
        replaceImportFrom(parseLogicalPath2astModule(logicalPath), logicalPathImport),
        settingsPackage.pathPackage.joinpath(*boxOfIdentifier).with_suffix(settingsPackage.fileExtension),
        {"isort": {"float_to_top": True, "profile": "black"}},
    )
    subprocess.run([sys.executable, "-m", "ruff", "format", pathFilename], check=True)
    return pathFilename
