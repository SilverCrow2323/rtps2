import unittest
from nexus_txn.recipes import validate_recipe, RecipeError, MAX_RECIPE_FILES, MAX_DEPENDENCIES, MAX_PATH_LENGTH
BASE = {"id":"sample","version":"1.0","archive_format":"zip","target":"mass",
        "files":[{"source":"bin/app.elf","destination":"APPS/sample/app.elf","sha256":"a"*64}],
        "requires":["runtime"],"post_install":"refresh-index"}
class RecipeTests(unittest.TestCase):
    def test_valid_recipe_is_normalized_and_non_executable(self):
        out = validate_recipe(BASE)
        self.assertEqual(out["files"][0]["destination"], "APPS/sample/app.elf")
        self.assertFalse(out["execution_enabled"])
    def test_reject_unknown_archive_format(self):
        with self.assertRaises(RecipeError): validate_recipe({**BASE,"archive_format":"7z"})
    def test_reject_unknown_target(self):
        with self.assertRaises(RecipeError): validate_recipe({**BASE,"target":"hdd-root"})
    def test_reject_traversal(self):
        bad = {**BASE,"files":[{**BASE["files"][0],"destination":"../BOOT.ELF"}]}
        with self.assertRaises(RecipeError): validate_recipe(bad)
    def test_reject_protected_destination(self):
        bad = {**BASE,"files":[{**BASE["files"][0],"destination":"SYS-CONF/BOOT.ELF"}]}
        with self.assertRaises(RecipeError): validate_recipe(bad)
    def test_reject_duplicate_destinations_case_insensitive(self):
        files = BASE["files"] + [{**BASE["files"][0],"source":"other.elf","destination":"apps/SAMPLE/app.elf"}]
        with self.assertRaises(RecipeError): validate_recipe({**BASE,"files":files})
    def test_reject_backslash_path(self):
        bad = {**BASE,"files":[{**BASE["files"][0],"destination":"APPS\\\\sample\\\\app.elf"}]}
        with self.assertRaises(RecipeError): validate_recipe(bad)
    def test_reject_ambiguous_raw_path_components(self):
        for field in ("source", "destination"):
            for value in ("APPS//sample/app.elf", "APPS/./sample/app.elf",
                          "APPS/sample/../app.elf", "APPS/sample/app.elf/",
                          "APPS/sample/\x01app.elf", "C:/APPS/sample/app.elf"):
                bad_file = {**BASE["files"][0], field: value}
                with self.subTest(field=field, path=value), self.assertRaises(RecipeError):
                    validate_recipe({**BASE, "files": [bad_file]})

    def test_reject_excessive_recipe_file_count(self):
        files = [dict(BASE["files"][0], source=f"file-{index}.bin", destination=f"APPS/sample/{index}.bin")
                 for index in range(MAX_RECIPE_FILES + 1)]
        with self.assertRaises(RecipeError): validate_recipe({**BASE, "files": files})

    def test_reject_excessive_dependency_count(self):
        requires = [f"dependency-{index}" for index in range(MAX_DEPENDENCIES + 1)]
        with self.assertRaises(RecipeError): validate_recipe({**BASE, "requires": requires})

    def test_dependency_budget_is_checked_before_validating_entries(self):
        requires = ["runtime"] * MAX_DEPENDENCIES + [None]
        with self.assertRaisesRegex(RecipeError, f"exceeds {MAX_DEPENDENCIES} dependencies"):
            validate_recipe({**BASE, "requires": requires})

    def test_reject_overlong_source_and_destination_paths(self):
        long_path = "A" * (MAX_PATH_LENGTH + 1)
        for field in ("source", "destination"):
            bad_file = {**BASE["files"][0], field: long_path}
            with self.subTest(field=field), self.assertRaises(RecipeError):
                validate_recipe({**BASE, "files": [bad_file]})


    def test_reject_non_string_enum_values_without_type_errors(self):
        for field, value in (("archive_format", []), ("target", {}), ("post_install", [])):
            with self.subTest(field=field), self.assertRaises(RecipeError):
                validate_recipe({**BASE, field: value})

    def test_reject_unsafe_recipe_and_dependency_identifiers(self):
        for field, value in (("id", "../escape"), ("id", "package name"),
                             ("requires", ["runtime", "bad/id"]),
                             ("requires", ["runtime", "line\\nbreak"])):
            with self.subTest(field=field, value=value), self.assertRaises(RecipeError):
                validate_recipe({**BASE, field: value})

    def test_dependency_ids_are_unique_case_insensitively(self):
        with self.assertRaises(RecipeError):
            validate_recipe({**BASE, "requires": ["runtime", "RUNTIME"]})

    def test_reject_bad_hash(self):
        bad = {**BASE,"files":[{**BASE["files"][0],"sha256":"not-a-hash"}]}
        with self.assertRaises(RecipeError): validate_recipe(bad)
    def test_reject_duplicate_dependencies(self):
        with self.assertRaises(RecipeError): validate_recipe({**BASE,"requires":["runtime","runtime"]})
    def test_reject_unapproved_post_install(self):
        with self.assertRaises(RecipeError): validate_recipe({**BASE,"post_install":"run-shell"})
    def test_reject_unicode_format_controls_and_non_nfc_paths(self):
        for value in ("APPS/sample/\u202eapp.elf", "APPS/sample/\u0085app.elf",
                      "APPS/sample/e\u0301.elf"):
            bad_file = {**BASE["files"][0], "destination": value}
            with self.subTest(path=value), self.assertRaises(RecipeError):
                validate_recipe({**BASE, "files": [bad_file]})

    def test_path_limit_counts_utf8_bytes_not_only_characters(self):
        long_path = "APPS/sample/" + "界" * 80 + ".elf"
        bad_file = {**BASE["files"][0], "destination": long_path}
        with self.assertRaises(RecipeError):
            validate_recipe({**BASE, "files": [bad_file]})


    def test_recipe_version_uses_a_bounded_numeric_format(self):
        for version in ("", "latest", "1..0", "1.0/unsafe", " 1.0"):
            with self.subTest(version=version), self.assertRaises(RecipeError):
                validate_recipe({**BASE, "version": version})

    def test_recipe_rejects_case_insensitive_self_dependency(self):
        with self.assertRaisesRegex(RecipeError, "cannot depend on itself"):
            validate_recipe({**BASE, "requires": ["SAMPLE"]})

    def test_reject_invalid_utf8_surrogate_in_source_and_destination(self):
        invalid_path = "APPS/sample/" + chr(0xD800) + ".elf"
        for field in ("source", "destination"):
            bad_file = {**BASE["files"][0], field: invalid_path}
            with self.subTest(field=field), self.assertRaises(RecipeError):
                validate_recipe({**BASE, "files": [bad_file]})


    def test_accepts_exact_recipe_and_dependency_limits(self):
        files = [
            {**BASE["files"][0], "source": f"source/{index}.bin",
             "destination": f"APPS/sample/{index}.bin"}
            for index in range(MAX_RECIPE_FILES)
        ]
        requires = [f"dependency-{index}" for index in range(MAX_DEPENDENCIES)]
        result = validate_recipe({**BASE, "files": files, "requires": requires})
        self.assertEqual(len(result["files"]), MAX_RECIPE_FILES)
        self.assertEqual(len(result["requires"]), MAX_DEPENDENCIES)
        self.assertFalse(result["execution_enabled"])

    def test_reject_source_file_used_as_parent_directory(self):
        files = [
            {**BASE["files"][0], "source": "bin/tool", "destination": "APPS/sample/tool"},
            {**BASE["files"][0], "source": "bin/tool/data", "destination": "APPS/sample/data"},
        ]
        with self.assertRaisesRegex(RecipeError, "source file path conflicts with parent path"):
            validate_recipe({**BASE, "files": files})

    def test_reject_destination_file_used_as_parent_directory(self):
        files = [
            {**BASE["files"][0], "source": "bin/first.elf", "destination": "APPS/sample"},
            {**BASE["files"][0], "source": "bin/second.elf", "destination": "APPS/sample/data.elf"},
        ]
        with self.assertRaisesRegex(RecipeError, "destination file path conflicts with parent path"):
            validate_recipe({**BASE, "files": files})



class RecipeSourceCaseCollisionTests(unittest.TestCase):
    def test_reject_source_paths_that_only_differ_by_case(self):
        files = [
            {**BASE["files"][0], "source": "bin/App.elf", "destination": "APPS/sample/first.elf"},
            {**BASE["files"][0], "source": "bin/app.elf", "destination": "APPS/sample/second.elf"},
        ]
        with self.assertRaisesRegex(RecipeError, "source contains case-colliding paths"):
            validate_recipe({**BASE, "files": files})

    def test_exact_source_reuse_for_multiple_destinations_remains_allowed(self):
        files = [
            {**BASE["files"][0], "source": "bin/shared.elf", "destination": "APPS/sample/first.elf"},
            {**BASE["files"][0], "source": "bin/shared.elf", "destination": "APPS/sample/second.elf"},
        ]
        result = validate_recipe({**BASE, "files": files})
        self.assertEqual([item["source"] for item in result["files"]],
                         ["bin/shared.elf", "bin/shared.elf"])


class RecipeSourceCaseCollisionTests(unittest.TestCase):
    def test_reject_source_paths_that_only_differ_by_case(self):
        files = [
            {**BASE["files"][0], "source": "bin/App.elf", "destination": "APPS/sample/first.elf"},
            {**BASE["files"][0], "source": "bin/app.elf", "destination": "APPS/sample/second.elf"},
        ]
        with self.assertRaisesRegex(RecipeError, "source contains case-colliding paths"):
            validate_recipe({**BASE, "files": files})

    def test_exact_source_reuse_for_multiple_destinations_remains_allowed(self):
        files = [
            {**BASE["files"][0], "source": "bin/shared.elf", "destination": "APPS/sample/first.elf"},
            {**BASE["files"][0], "source": "bin/shared.elf", "destination": "APPS/sample/second.elf"},
        ]
        result = validate_recipe({**BASE, "files": files})
        self.assertEqual([item["source"] for item in result["files"]],
                         ["bin/shared.elf", "bin/shared.elf"])


class RecipeFileSchemaTests(unittest.TestCase):
    def test_reject_unknown_recipe_file_fields(self):
        bad_file = {**BASE["files"][0], "execute": "shell"}
        with self.assertRaisesRegex(RecipeError, "unknown recipe file fields: execute"):
            validate_recipe({**BASE, "files": [bad_file]})

    def test_reject_missing_recipe_file_fields_explicitly(self):
        bad_file = {"source": "bin/app.elf", "destination": "APPS/sample/app.elf"}
        with self.assertRaisesRegex(RecipeError, "missing recipe file fields: sha256"):
            validate_recipe({**BASE, "files": [bad_file]})


if __name__ == "__main__": unittest.main()


class RecipePortablePathTests(unittest.TestCase):
    def test_rejects_reserved_and_trailing_dot_or_space_components(self):
        for path in ("APPS/sample/CON", "APPS/sample/aux.txt", "APPS/sample/trailing.", "APPS/sample/trailing "):
            bad_file = {**BASE["files"][0], "destination": path}
            with self.subTest(path=path), self.assertRaisesRegex(RecipeError, "non-portable path component"):
                validate_recipe({**BASE, "files": [bad_file]})

    def test_accepts_ordinary_names_and_rejects_excessive_path_depth(self):
        ordinary = {**BASE["files"][0], "destination": "APPS/sample/ordinary-file.bin"}
        self.assertEqual(validate_recipe({**BASE, "files": [ordinary]})["files"][0]["destination"], ordinary["destination"])
        deep = "/".join(["APPS", "sample"] + [f"d{index}" for index in range(31)] + ["file.bin"])
        with self.assertRaisesRegex(RecipeError, "32-component path limit"):
            validate_recipe({**BASE, "files": [{**BASE["files"][0], "destination": deep}]})


