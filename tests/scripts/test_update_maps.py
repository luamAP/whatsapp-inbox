"""Testes do utilitário ``scripts/update_maps.py``."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "update_maps.py"


class UpdateMapsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # -- helpers ---------------------------------------------------------
    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root), *args],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )

    def write_text(self, relative: str, content: str = "") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_map(self, relative: str, content: str) -> Path:
        return self.write_text(relative, content)

    def simple_map(self, rows: str) -> str:
        return (
            "# Mapa de Teste\n\n"
            "| Caminho | Tipo | Descrição |\n"
            "|---|---|---|\n"
            f"{rows}"
        )

    # -- testes ----------------------------------------------------------
    def test_check_detects_missing_map_unlisted_file_and_removed_entry(self) -> None:
        self.write_text("existente.txt", "ok")
        self.write_text("novo.txt", "novo")
        for index in range(6):
            self.write_text(f"grande/arquivo{index}.txt", "x")

        self.write_map(
            "MAP.md",
            self.simple_map(
                "| `existente.txt` | Arquivo | Descrição manual. |\n"
                "| `removido.txt` | Arquivo | Entrada obsoleta. |\n"
            ),
        )

        result = self.run_script("--check")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("MAP.md ausente", result.stdout)
        self.assertIn("grande", result.stdout)
        self.assertIn("novo.txt", result.stdout)
        self.assertIn("removido.txt", result.stdout)

    def test_check_detects_broken_link(self) -> None:
        self.write_map(
            "MAP.md",
            "# Mapa de Teste\n\n"
            "- [`fantasma.md`](fantasma.md)\n",
        )

        result = self.run_script("--check")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Links quebrados", result.stdout)
        self.assertIn("fantasma.md", result.stdout)

    def test_write_creates_secondary_maps_and_updates_parent_links(self) -> None:
        for index in range(6):
            self.write_text(f"pkg/arquivo{index}.txt", "x")
        self.write_text("grupo/sub/arquivo.txt", "x")
        self.write_map(
            "MAP.md",
            self.simple_map(
                "| `pkg/` | Pasta | Pacote com arquivos. |\n"
                "| `grupo/` | Pasta | Grupo com subpasta. |\n"
            ),
        )

        result = self.run_script("--write")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.root / "pkg" / "MAP.md").is_file())
        self.assertTrue((self.root / "grupo" / "MAP.md").is_file())

        root_map = (self.root / "MAP.md").read_text(encoding="utf-8")
        self.assertIn("pkg/MAP.md", root_map)
        self.assertIn("grupo/MAP.md", root_map)
        self.assertIn("Pacote com arquivos.", root_map)
        self.assertIn("Grupo com subpasta.", root_map)

        check = self.run_script("--check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_write_preserves_manual_content_and_descriptions(self) -> None:
        self.write_text("existente.txt", "ok")
        self.write_text("novo.txt", "novo")
        self.write_map(
            "MAP.md",
            "# Título Manual\n\n"
            "> Aviso humano que não pode desaparecer.\n\n"
            "| Caminho | Status | Descrição |\n"
            "|---|---|---|\n"
            "| `existente.txt` | Ativo | Descrição manual existente. |\n\n"
            "## Seção Extra\n"
            "Conteúdo extra preservado.\n",
        )

        result = self.run_script("--write")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        updated = (self.root / "MAP.md").read_text(encoding="utf-8")
        self.assertIn("# Título Manual", updated)
        self.assertIn("> Aviso humano que não pode desaparecer.", updated)
        self.assertIn("| Caminho | Status | Descrição |", updated)
        self.assertIn("| `existente.txt` | Ativo | Descrição manual existente. |", updated)
        self.assertIn("## Seção Extra", updated)
        self.assertIn("Conteúdo extra preservado.", updated)
        self.assertIn("novo.txt", updated)

        check = self.run_script("--check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_referencias_map_is_protected_and_internals_are_not_indexed(self) -> None:
        sentinel = "# SENTINELA — NÃO ALTERAR\n\nConteúdo manual.\n"
        self.write_map("referencias/MAP.md", sentinel)
        self.write_text("referencias/segredo.txt", "x")
        self.write_text("referencias/interno/arquivo.txt", "x")
        self.write_map(
            "MAP.md",
            self.simple_map(
                "| [`referencias/`](referencias/MAP.md) | Pasta | Somente leitura. |\n"
            ),
        )

        result = self.run_script("--write")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.root / "referencias" / "MAP.md").read_text(encoding="utf-8"), sentinel)

        root_map = (self.root / "MAP.md").read_text(encoding="utf-8")
        self.assertIn("referencias/MAP.md", root_map)
        self.assertNotIn("segredo.txt", root_map)
        self.assertNotIn("interno", root_map)
        self.assertFalse((self.root / "referencias" / "interno" / "MAP.md").exists())

        check = self.run_script("--check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_ignored_entries_are_not_indexed_but_env_example_is_kept(self) -> None:
        for index in range(6):
            self.write_text(f"proj/arquivo{index}.txt", "x")
        self.write_text("proj/.env.example", "EXAMPLE=1\n")
        self.write_text("proj/.env", "SECRET=1\n")
        self.write_text("proj/.env.local", "SECRET=1\n")
        self.write_text("proj/main.pyc", "x")
        self.write_text("proj/.DS_Store", "x")
        self.write_text("proj/Thumbs.db", "x")
        ignored_dirs = [
            ".git",
            ".agents",
            "node_modules",
            "__pycache__",
            ".pytest_cache",
            ".venv",
            "venv",
            "dist",
            ".vite",
            "media",
        ]
        for directory in ignored_dirs:
            self.write_text(f"proj/{directory}/arquivo.txt", "x")

        self.write_map(
            "MAP.md",
            self.simple_map("| `proj/` | Pasta | Projeto de teste. |\n"),
        )

        result = self.run_script("--write")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        proj_map = (self.root / "proj" / "MAP.md").read_text(encoding="utf-8")
        self.assertIn("`arquivo0.txt`", proj_map)
        self.assertIn("`arquivo5.txt`", proj_map)
        self.assertIn("`.env.example`", proj_map)
        self.assertNotIn("`.env`", proj_map)
        self.assertNotIn("`.env.local`", proj_map)
        self.assertNotIn("`main.pyc`", proj_map)
        self.assertNotIn("`.DS_Store`", proj_map)
        self.assertNotIn("`Thumbs.db`", proj_map)
        for directory in ignored_dirs:
            self.assertNotIn(f"`{directory}/`", proj_map)
            self.assertFalse((self.root / "proj" / directory / "MAP.md").exists())

        check = self.run_script("--check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_agents_directory_is_ignored_and_stale_entry_removed(self) -> None:
        self.write_text(".agents/skills/opencode-cli-worker/SKILL.md", "---\nname: x\n---\n")
        self.write_text("README.md", "ok")
        self.write_map(
            "MAP.md",
            self.simple_map(
                "| [`README.md`](README.md) | Arquivo | Doc. |\n"
                "| [`.agents/`](.agents/MAP.md) | Pasta | Obsoleto. |\n"
            ),
        )

        check_before = self.run_script("--check")
        self.assertEqual(check_before.returncode, 1, check_before.stdout + check_before.stderr)

        result = self.run_script("--write")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.root / ".agents" / "MAP.md").exists())
        self.assertFalse((self.root / ".agents" / "skills" / "MAP.md").exists())
        root_map = (self.root / "MAP.md").read_text(encoding="utf-8")
        self.assertNotIn(".agents/", root_map)
        self.assertIn("README.md", root_map)

    def test_check_accepts_descriptive_link_label_and_short_separator(self) -> None:
        self.write_text("principal.md", "ok")
        self.write_map(
            "MAP.md",
            "# Mapa de Teste\n\n"
            "| Caminho | Descrição |\n"
            "|--|--|\n"
            "| [Documento principal](principal.md) | Descrição manual. |\n",
        )

        result = self.run_script("--check")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_check_detects_stale_entry_with_short_separator(self) -> None:
        self.write_text("mantido.txt", "ok")
        self.write_map(
            "MAP.md",
            "# Mapa de Teste\n\n"
            "| Caminho | Descrição |\n"
            "|--|--|\n"
            "| `mantido.txt` | Mantido. |\n"
            "| `removido.txt` | Removido. |\n",
        )

        result = self.run_script("--check")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("removido.txt", result.stdout)

    def test_referencias_without_parent_link_is_flagged_and_fixed(self) -> None:
        sentinel = "# SENTINELA — NÃO ALTERAR\n"
        self.write_map("referencias/MAP.md", sentinel)
        self.write_text("referencias/interno.txt", "x")
        self.write_map(
            "MAP.md",
            self.simple_map("| `referencias/` | Pasta | Somente leitura. |\n"),
        )

        check = self.run_script("--check")
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn("referencias/MAP.md", check.stdout)

        result = self.run_script("--write")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.root / "referencias" / "MAP.md").read_text(encoding="utf-8"), sentinel)
        self.assertIn("referencias/MAP.md", (self.root / "MAP.md").read_text(encoding="utf-8"))

        check_after = self.run_script("--check")
        self.assertEqual(check_after.returncode, 0, check_after.stdout + check_after.stderr)

    def test_write_removes_stale_entry_and_check_passes_afterwards(self) -> None:
        self.write_text("mantido.txt", "ok")
        self.write_map(
            "MAP.md",
            self.simple_map(
                "| `mantido.txt` | Arquivo | Mantido. |\n"
                "| `removido.txt` | Arquivo | Removido. |\n"
            ),
        )

        result = self.run_script("--write")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        updated = (self.root / "MAP.md").read_text(encoding="utf-8")
        self.assertNotIn("removido.txt", updated)
        self.assertIn("mantido.txt", updated)

        check = self.run_script("--check")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)


if __name__ == "__main__":
    unittest.main()
