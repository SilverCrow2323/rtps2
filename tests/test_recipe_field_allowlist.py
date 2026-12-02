import unittest

from nexus_txn.recipes import RecipeError, validate_recipe


BASE = {
    "id": "sample",
    "version": "1.0",
    "archive_format": "zip",
    "target": "mass",
    "files": [{
        "source": "bin/app.elf",
        "destination": "APPS/sample/app.elf",
        "sha256": "a" * 64,
    }],
    "requires": ["runtime"],
    "post_install": "refresh-index",
}


class RecipeFieldAllowlistTests(unittest.TestCase):
    def test_accepts_the_documented_non_executable_recipe_shape(self):
        normalized = validate_recipe(BASE)
        self.assertFalse(normalized["execution_enabled"])

    def test_rejects_unknown_fields_instead_of_silently_ignoring_them(self):
        for field, value in (
            ("command", "rm -rf"),
            ("script", "install now"),
            ("execution_enabled", True),
            ("target_path", "../../BOOT"),
        ):
            with self.subTest(field=field), self.assertRaisesRegex(RecipeError, "unknown recipe fields"):
                validate_recipe({**BASE, field: value})


if __name__ == "__main__":
    unittest.main()
