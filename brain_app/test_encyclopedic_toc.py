from django.test import SimpleTestCase

from brain_app.services import _ensure_encyclopedic_toc


class EncyclopedicTableOfContentsTests(SimpleTestCase):
    def test_adds_nested_indonesian_toc_after_lead(self):
        answer = """# Ayumi Hamasaki

Ayumi Hamasaki adalah penyanyi Jepang.

## Kehidupan awal
### Masa kecil
## Karier
### Debut
## Diskografi
## Penghargaan
## Referensi
"""
        result = _ensure_encyclopedic_toc(answer, "id")
        self.assertIn("## Daftar Isi", result)
        self.assertIn("- [Kehidupan awal](#kehidupan-awal)", result)
        self.assertIn("  - [Masa kecil](#masa-kecil)", result)
        self.assertLess(result.index("## Daftar Isi"), result.index("## Kehidupan awal"))
        self.assertLess(result.index("Ayumi Hamasaki adalah"), result.index("## Daftar Isi"))

    def test_adds_english_toc_for_english_response(self):
        answer = """# Example

Opening paragraph.

## Background
## Career
## Works
## Legacy
"""
        result = _ensure_encyclopedic_toc(answer, "en")
        self.assertIn("## Table of Contents", result)
        self.assertIn("- [Background](#background)", result)

    def test_does_not_add_toc_to_short_answers_or_duplicate_existing_toc(self):
        short = "# Title\\n\\nIntro.\\n\\n## One\\n## Two\\n"
        self.assertEqual(_ensure_encyclopedic_toc(short), short)

        existing = (
            "# Title\\n\\nIntro.\\n\\n## Daftar Isi\\n- [One](#one)\\n"
            "## One\\n## Two\\n## Three\\n## Four\\n"
        )
        self.assertEqual(_ensure_encyclopedic_toc(existing), existing)

    def test_ignores_headings_inside_fenced_code_blocks(self):
        answer = """# Example

Intro.

```markdown
## Fake heading
## Another fake heading
```

## Background
## Career
## Works
## Legacy
"""
        result = _ensure_encyclopedic_toc(answer)
        self.assertIn("## Daftar Isi", result)
        self.assertNotIn("[Fake heading]", result)
