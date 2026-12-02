"""Strict, non-executing package recipe validation for NEXUS.
Recipes describe intent only. This module never extracts archives or writes devices.
"""
from pathlib import PurePosixPath
import re
import unicodedata
class RecipeError(ValueError): pass
ARCHIVE_FORMATS = {"zip", "psu", "sas"}
POST_INSTALL = {"none", "refresh-index", "manual-review", "restart-frontend"}
PROTECTED = {"BOOT", "SYS-CONF", "SYSTEM", "OSDSYS", "FMCB", "FHDB", "PSBBN", "PS2BBL"}
TARGETS = {"mc0", "mc1", "mass", "mmce", "pfs"}
MAX_RECIPE_FILES = 4096
MAX_DEPENDENCIES = 256
MAX_PATH_LENGTH = 240
MAX_PATH_COMPONENTS = 32
PORTABLE_RESERVED_COMPONENT = re.compile(r"^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\\..*)?$", re.IGNORECASE)
ALLOWED_FILE_FIELDS = frozenset({"source", "destination", "sha256"})
ALLOWED_RECIPE_FIELDS = frozenset({"id", "version", "archive_format", "target", "files", "requires", "post_install"})
PACKAGE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
VERSION_RE = re.compile(r"^\d+(?:\.\d+){0,2}(?:[-+][A-Za-z0-9.-]+)?$")

def _safe_relative(value, field):
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        raise RecipeError(f"{field} must be a safe relative POSIX path")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise RecipeError(f"{field} must be valid UTF-8") from exc
    if len(encoded) > MAX_PATH_LENGTH:
        raise RecipeError(f"{field} exceeds the {MAX_PATH_LENGTH}-byte path limit")
    if value != unicodedata.normalize("NFC", value):
        raise RecipeError(f"{field} must use NFC-normalized Unicode")
    if any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in value):
        raise RecipeError(f"{field} contains a Unicode control or format character")
    # Inspect the raw spelling before PurePosixPath normalizes repeated
    # separators and dot components away.
    raw_parts = value.split("/")
    if len(raw_parts) > MAX_PATH_COMPONENTS:
        raise RecipeError(f"{field} exceeds the {MAX_PATH_COMPONENTS}-component path limit")
    if (
        value.startswith("/")
        or value.endswith("/")
        or any(part in {"", ".", ".."} for part in raw_parts)
        or ":" in value
    ):
        raise RecipeError(f"{field} contains an unsafe or ambiguous path")
    path = PurePosixPath(value)
    if any(part.endswith((".", " ")) or PORTABLE_RESERVED_COMPONENT.fullmatch(part) for part in path.parts):
        raise RecipeError(f"{field} contains a non-portable path component")
    if path.is_absolute() or path.as_posix() != value:
        raise RecipeError(f"{field} contains an unsafe path")
    if any(part.upper() in PROTECTED or part.upper().startswith(("BOOT.", "SYS-CONF.")) for part in path.parts):
        raise RecipeError(f"{field} targets a protected system path")
    return path

def _reject_file_parent_collisions(paths, field):
    """Reject file paths that are also parents of other files in the same tree."""
    normalized = {path.casefold() for path in paths}
    for value in normalized:
        parts = value.split("/")
        for index in range(1, len(parts)):
            parent = "/".join(parts[:index])
            if parent in normalized:
                raise RecipeError(
                    f"{field} file path conflicts with parent path: {parent}"
                )


def _reject_case_colliding_source_paths(paths):
    """Reject source names that differ only by case across host filesystems."""
    seen = {}
    for value in paths:
        folded = value.casefold()
        previous = seen.get(folded)
        if previous is not None and previous != value:
            raise RecipeError(
                f"source contains case-colliding paths: {previous} and {value}"
            )
        seen[folded] = value


def _safe_package_id(value, field):
    if not isinstance(value, str) or not PACKAGE_ID.fullmatch(value):
        raise RecipeError(f"{field} must be a safe package identifier")
    return value


def validate_recipe(recipe):
    """Validate a recipe schema and return a normalized, non-executable copy."""
    if not isinstance(recipe, dict): raise RecipeError("recipe must be an object")
    unknown = set(recipe) - ALLOWED_RECIPE_FIELDS
    if unknown:
        names = ", ".join(sorted(str(name) for name in unknown))
        raise RecipeError(f"unknown recipe fields: {names}")
    for field in ("id", "version", "archive_format", "target", "files"):
        if field not in recipe: raise RecipeError(f"missing recipe field: {field}")
    _safe_package_id(recipe["id"], "recipe id")
    if not isinstance(recipe["version"], str) or not VERSION_RE.fullmatch(recipe["version"]): raise RecipeError("recipe version must be a dotted numeric version with an optional suffix")
    archive = recipe["archive_format"]
    if not isinstance(archive, str) or archive not in ARCHIVE_FORMATS: raise RecipeError(f"unsupported archive format: {archive!r}")
    target = recipe["target"]
    if not isinstance(target, str) or target not in TARGETS: raise RecipeError(f"unsupported target class: {target!r}")
    files = recipe["files"]
    if not isinstance(files, list) or not files: raise RecipeError("recipe files must be a non-empty list")
    if len(files) > MAX_RECIPE_FILES: raise RecipeError(f"recipe exceeds {MAX_RECIPE_FILES} file entries")
    normalized, seen = [], set()
    source_paths, destination_paths = [], []
    for item in files:
        if not isinstance(item, dict): raise RecipeError("each recipe file must be an object")
        unknown_file_fields = set(item) - ALLOWED_FILE_FIELDS
        if unknown_file_fields:
            names = ", ".join(sorted(str(name) for name in unknown_file_fields))
            raise RecipeError(f"unknown recipe file fields: {names}")
        missing_file_fields = ALLOWED_FILE_FIELDS - set(item)
        if missing_file_fields:
            names = ", ".join(sorted(missing_file_fields))
            raise RecipeError(f"missing recipe file fields: {names}")
        source = _safe_relative(item.get("source"), "source")
        destination = _safe_relative(item.get("destination"), "destination")
        source_paths.append(source.as_posix())
        destination_paths.append(destination.as_posix())
        digest = item.get("sha256")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest):
            raise RecipeError("each recipe file needs a valid SHA-256")
        key = destination.as_posix().casefold()
        if key in seen: raise RecipeError(f"duplicate destination: {destination}")
        seen.add(key)
        normalized.append({"source": source.as_posix(), "destination": destination.as_posix(), "sha256": digest.lower()})
    _reject_file_parent_collisions(source_paths, "source")
    _reject_file_parent_collisions(destination_paths, "destination")
    _reject_case_colliding_source_paths(source_paths)
    requires = recipe.get("requires", [])
    if not isinstance(requires, list):
        raise RecipeError("requires must be a list of non-empty package IDs")
    if len(requires) > MAX_DEPENDENCIES:
        raise RecipeError(f"recipe exceeds {MAX_DEPENDENCIES} dependencies")
    requires = [_safe_package_id(value, "dependency ID") for value in requires]
    if len({value.casefold() for value in requires}) != len(requires): raise RecipeError("requires contains duplicate package IDs")
    if recipe["id"].casefold() in {value.casefold() for value in requires}: raise RecipeError("recipe cannot depend on itself")
    post = recipe.get("post_install", "manual-review")
    if not isinstance(post, str) or post not in POST_INSTALL: raise RecipeError(f"unsupported post_install action: {post!r}")
    return {"id": recipe["id"], "version": recipe["version"], "archive_format": archive,
            "target": target, "files": normalized, "requires": list(requires), "post_install": post,
            "execution_enabled": False}
