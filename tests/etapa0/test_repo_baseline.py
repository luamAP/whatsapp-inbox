"""Testes do baseline do repositório, Git, .gitignore e documentação da Etapa 0."""

import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestRepoBaseline(unittest.TestCase):
    """Validações de baseline Git, .gitignore e integridade documental da Etapa 0."""

    def test_git_initialized_on_main_branch(self) -> None:
        self.assertTrue((REPO_ROOT / ".git").is_dir(), "Diretório .git não encontrado na raiz")
        proc = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "symbolic-ref", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "main")

    def test_gitignore_rules_and_check_ignore(self) -> None:
        gitignore_path = REPO_ROOT / ".gitignore"
        self.assertTrue(gitignore_path.is_file(), ".gitignore não encontrado na raiz")
        lines = [
            line.strip()
            for line in gitignore_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        required_rules = (
            ".env",
            ".env.*",
            "!.env.example",
            "*.pem",
            "*.key",
            "__pycache__/",
            ".pytest_cache/",
            "node_modules/",
            "referencias/",
        )
        for rule in required_rules:
            self.assertIn(rule, lines, f"Regra obrigatória ausente no .gitignore: {rule}")

        ignored_ref = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "check-ignore", "referencias/"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ignored_ref.returncode, 0, "referencias/ deveria ser ignorado pelo .gitignore")

    def test_maps_and_etapa0_docs_integrity(self) -> None:
        required_docs = (
            "AGENTS.md",
            "MAP.md",
            "docs/MAP.md",
            "docs/versions/MAP.md",
            "docs/versions/v1/MAP.md",
            "referencias/MAP.md",
            "docs/versions/v1/etapa0/SPEC.md",
            "docs/versions/v1/etapa0/DECISIONS.md",
        )
        for rel_path in required_docs:
            full_path = REPO_ROOT / rel_path
            self.assertTrue(full_path.is_file(), f"Documento obrigatório ausente: {rel_path}")
            self.assertTrue(full_path.read_text(encoding="utf-8").strip(), f"Documento vazio: {rel_path}")

        decisions_text = (REPO_ROOT / "docs/versions/v1/etapa0/DECISIONS.md").read_text(encoding="utf-8")
        status_lines = [line for line in decisions_text.splitlines() if line.startswith("**Status:**")]
        self.assertTrue(status_lines, "Linha '**Status:**' ausente em DECISIONS.md")
        self.assertIn("APROVADO", status_lines[0].upper())
        self.assertNotIn("AGUARDANDO APROVAÇÃO", status_lines[0].upper())


if __name__ == "__main__":
    unittest.main()
