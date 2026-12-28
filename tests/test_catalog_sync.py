import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from ada_turbo.catalog import COMMAND_MAP, COMMAND_TO_AGENT, COMMAND_TO_SLUG

ROOT = Path(__file__).parent.parent.resolve()


class TestCatalogSync(unittest.TestCase):
    def test_command_maps_have_26_matching_entries(self):
        self.assertEqual(len(COMMAND_MAP), 26)
        self.assertEqual(set(COMMAND_MAP.keys()), set(COMMAND_TO_AGENT.keys()))
        self.assertEqual(set(COMMAND_MAP.keys()), set(COMMAND_TO_SLUG.keys()))

    def test_sprite_atlas_contains_all_26_slugs(self):
        atlas = json.loads((ROOT / "static" / "sprite_atlas.json").read_text(encoding="utf-8"))
        self.assertEqual(set(atlas["rows"].keys()), set(COMMAND_TO_SLUG.values()))
        self.assertTrue((ROOT / "static" / "sprite_atlas.png").is_file())

    def test_frontend_data_js_contains_all_26_slugs(self):
        js = (ROOT / "static" / "js" / "data.js").read_text(encoding="utf-8")
        found = set(re.findall(r'slug:"([^"]+)"', js))
        self.assertEqual(found, set(COMMAND_TO_SLUG.values()))

    def test_skill_docs_list_all_commands(self):
        for skill_file in ("SKILL.md", "SKILL_en.md"):
            text = (ROOT / "skill" / "kaynak" / skill_file).read_text(encoding="utf-8")
            missing = [cmd for cmd in COMMAND_MAP if cmd not in text]
            self.assertEqual(missing, [], f"Missing commands in {skill_file}: {missing}")

    def test_references_in_sync_with_skill(self):
        src_refs = {p.name: p.read_bytes() for p in sorted((ROOT / "references").glob("*.md"))}
        dst_refs = {p.name: p.read_bytes() for p in sorted((ROOT / "skill" / "kaynak" / "references").glob("*.md"))}
        self.assertEqual(set(src_refs.keys()), set(dst_refs.keys()))
        for name, raw in src_refs.items():
            self.assertEqual(raw, dst_refs[name], f"Out-of-sync reference: {name}")


if __name__ == "__main__":
    unittest.main()
