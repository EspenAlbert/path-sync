from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any


class LessThanZero(BuildHookInterface):
    def dependencies(self) -> list[str]:
        return self.metadata.config["dependency-groups"][self.config["dependencyGroup"]]

    def initialize(self, _version: str, build_data: dict[str, Any]) -> None:
        sys.path.insert(0, self.root)
        from scripts.less_than_zero import writeLessThanZero

        logicalPath: str = self.config["logicalPath"]
        self.pathFilename: Path = writeLessThanZero(
            logicalPath, self.config["logicalPathImport"], self.config["filestemAppend"]
        )
        relativePathFilename: str = logicalPath.replace(".", "/") + self.pathFilename.suffix
        self.build_config.target_config["exclude"].append("/" + relativePathFilename)
        build_data["force_include"][str(self.pathFilename)] = relativePathFilename

    def finalize(self, _version: str, _build_data: dict[str, Any], _artifact_path: str) -> None:
        self.pathFilename.unlink()
