#!/usr/bin/env python3
"""Verifica e atualiza os mapas (`MAP.md`) do repositório.

Regras implementadas (ver ``AGENTS.md`` §1):

- Toda pasta com mais de 5 arquivos não ignorados ou com subpastas que
  possuam conteúdo próprio deve ter um ``MAP.md`` local referenciado no
  ``MAP.md`` da pasta pai.
- A pasta ``referencias/`` é estritamente protegida: seu ``MAP.md`` nunca é
  alterado e seus arquivos internos nunca são percorridos/indexados.
- Arquivos e diretórios auxiliares (``.git``, ``.agents``, ``.env``, ``node_modules``,
  caches, builds etc.) são sempre ignorados, mantendo ``.env.example``.
- Ao atualizar um mapa existente, o conteúdo humano (títulos, avisos, notas,
  seções extras, colunas extras e descrições manuais) é preservado. Apenas
  linhas de tabela obsoletas são removidas e itens novos são adicionados.

Uso::

    python3 scripts/update_maps.py --check
    python3 scripts/update_maps.py --write

Sem dependências externas: apenas a biblioteca padrão do Python 3.10+.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import posixpath
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

MAP_NAME = "MAP.md"
PROTECTED_DIR = "referencias"
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")

IGNORED_NAMES = {
    ".git",
    ".agents",
    ".env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    "dist",
    ".vite",
    "media",
    ".DS_Store",
    "Thumbs.db",
}
IGNORED_GLOBS = ("*.pyc",)
EXTERNAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


# ---------------------------------------------------------------------------
# Estruturas
# ---------------------------------------------------------------------------
@dataclass
class Node:
    path: Path
    rel: str
    files: list[str] = field(default_factory=list)
    dirs: list[str] = field(default_factory=list)
    has_map: bool = False
    needs_map: bool = False
    has_content: bool = False
    protected: bool = False

    @property
    def label(self) -> str:
        return self.rel or "."


@dataclass
class Link:
    line_index: int
    target: str


@dataclass
class Row:
    line_index: int
    cells: list[str]
    path: str | None


@dataclass
class Table:
    start: int
    end: int
    header: list[str]
    rows: list[Row]
    path_col: int
    type_col: int | None
    desc_col: int | None


@dataclass
class MapInfo:
    lines: list[str]
    links: list[Link]
    tables: list[Table]


# ---------------------------------------------------------------------------
# Utilidades de caminhos e filtros
# ---------------------------------------------------------------------------
def is_ignored(name: str) -> bool:
    if name == ".env.example":
        return False
    if name == ".env" or name.startswith(".env."):
        return True
    if name in IGNORED_NAMES:
        return True
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in IGNORED_GLOBS)


def normalize_rel(value: str) -> str:
    text = value.strip().strip("`").strip()
    text = text.replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    if not text:
        return ""
    text = posixpath.normpath(text)
    if text == ".":
        return ""
    return text.strip("/")


def clean_label(value: str) -> str:
    text = value.strip().strip("`").strip()
    if len(text) >= 4 and text.startswith(("**", "__")) and text.endswith(text[:2]):
        text = text[2:-2].strip()
    return text


def extract_first_path(cell: str) -> str:
    match = LINK_RE.search(cell)
    if match:
        label = clean_label(match.group(1))
        target = clean_label(match.group(2))
        label_rel = normalize_rel(unquote(label)) if label else ""
        target_rel = (
            normalize_rel(unquote(target))
            if target and not EXTERNAL_SCHEME_RE.match(target)
            else ""
        )
        if label_rel and not EXTERNAL_SCHEME_RE.match(label):
            if label_rel == target_rel:
                return label_rel
            # Linha de pasta apontando para o MAP.md dela (ou para um item
            # dentro dela) representa a própria pasta.
            if target_rel.startswith(label_rel + "/"):
                return label_rel
            # Rótulos descritivos (ex.: "Documento principal") não são
            # caminhos: nesse caso vale o destino do link.
            if "/" in label_rel or "." in Path(label_rel).name:
                return label_rel
            if target_rel:
                return target_rel
            return label_rel
        return target_rel
    return normalize_rel(clean_label(cell))


def link_target_rel(target: str) -> str | None:
    text = target.strip()
    text = text.split("#", 1)[0].split("?", 1)[0].strip()
    if not text or text.startswith("#"):
        return None
    if EXTERNAL_SCHEME_RE.match(text):
        return None
    return normalize_rel(unquote(text))


# ---------------------------------------------------------------------------
# Parsing de MAP.md
# ---------------------------------------------------------------------------
def is_table_line(line: str) -> bool:
    return line.strip().startswith("|")


def split_cells(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def is_separator(cells: list[str]) -> bool:
    if not cells:
        return False
    for cell in cells:
        compact = cell.replace(" ", "")
        if not re.fullmatch(r":?-+:?", compact):
            return False
    return True


def find_path_col(header: list[str]) -> int:
    for index, cell in enumerate(header):
        lowered = cell.lower()
        if any(key in lowered for key in ("caminho", "arquivo", "pasta", "item", "path")):
            return index
    return 0


def find_type_col(header: list[str]) -> int | None:
    for index, cell in enumerate(header):
        if cell.lower() in {"tipo", "type"}:
            return index
    return None


def parse_map(lines: list[str]) -> MapInfo:
    links: list[Link] = []
    for line_index, line in enumerate(lines):
        for match in LINK_RE.finditer(line):
            links.append(Link(line_index=line_index, target=match.group(2).strip()))

    tables: list[Table] = []
    index = 0
    while index < len(lines):
        if not is_table_line(lines[index]):
            index += 1
            continue
        block_start = index
        block_end = index
        while block_end < len(lines) and is_table_line(lines[block_end]):
            block_end += 1
        block = lines[block_start:block_end]
        if len(block) >= 2:
            header = split_cells(block[0])
            separator = split_cells(block[1])
            if is_separator(separator):
                path_col = find_path_col(header)
                rows: list[Row] = []
                for offset, row_line in enumerate(block[2:], start=block_start + 2):
                    cells = split_cells(row_line)
                    path = extract_first_path(cells[path_col]) if path_col < len(cells) else ""
                    rows.append(Row(line_index=offset, cells=cells, path=path or None))
                tables.append(
                    Table(
                        start=block_start,
                        end=block_end,
                        header=header,
                        rows=rows,
                        path_col=path_col,
                        type_col=find_type_col(header),
                        desc_col=len(header) - 1 if header else None,
                    )
                )
        index = block_end
    return MapInfo(lines=lines, links=links, tables=tables)


def declared_paths(info: MapInfo) -> set[str]:
    declared: set[str] = set()
    for table in info.tables:
        for row in table.rows:
            if row.path and not row.path.startswith(".."):
                declared.add(row.path)
    for link in info.links:
        rel = link_target_rel(link.target)
        if rel and not rel.startswith(".."):
            declared.add(rel)
    return declared


def is_covered(name: str, is_dir: bool, declared: set[str]) -> bool:
    if name in declared:
        return True
    if not is_dir:
        return False
    prefix = name + "/"
    return any(item == name or item.startswith(prefix) for item in declared)


def row_is_stale(node: Node, row: Row) -> bool:
    if not row.path:
        return False
    first_segment = row.path.split("/", 1)[0]
    if is_ignored(first_segment):
        return True
    return not (node.path / row.path).exists()


def resolve_link(map_path: Path, target: str) -> Path | None:
    text = target.strip().split("#", 1)[0].split("?", 1)[0].strip()
    if not text or text.startswith("#") or EXTERNAL_SCHEME_RE.match(text):
        return None
    return (map_path.parent / unquote(text)).resolve()


def link_points_to(map_path: Path, target: str, destination: Path) -> bool:
    resolved = resolve_link(map_path, target)
    return resolved is not None and resolved == destination.resolve()


# ---------------------------------------------------------------------------
# Varredura do repositório
# ---------------------------------------------------------------------------
def scan_node(path: Path, rel: str, nodes: dict[str, Node], protected: bool = False) -> Node:
    node = Node(path=path, rel=rel, protected=protected)
    if protected:
        node.has_map = (path / MAP_NAME).is_file()
        node.has_content = True
        node.needs_map = True
        nodes[rel] = node
        return node

    try:
        entries = sorted(os.scandir(path), key=lambda entry: entry.name)
    except OSError:
        entries = []

    for entry in entries:
        if is_ignored(entry.name):
            continue
        if entry.is_dir():
            node.dirs.append(entry.name)
        elif entry.is_file():
            node.files.append(entry.name)

    node.has_map = (path / MAP_NAME).is_file()
    content_files = [name for name in node.files if name != MAP_NAME]

    child_has_content = False
    for name in node.dirs:
        child_rel = f"{rel}/{name}" if rel else name
        child_protected = bool(not rel and name == PROTECTED_DIR)
        child = scan_node(path / name, child_rel, nodes, protected=child_protected)
        child_has_content = child_has_content or child.has_content

    node.has_content = bool(content_files) or child_has_content
    node.needs_map = len(content_files) > 5 or child_has_content
    nodes[rel] = node
    return node


def scan_repository(root: Path) -> dict[str, Node]:
    nodes: dict[str, Node] = {}
    scan_node(root, "", nodes)
    return nodes


def direct_items(node: Node) -> list[tuple[str, bool]]:
    items: list[tuple[str, bool]] = []
    for name in node.files:
        if name != MAP_NAME:
            items.append((name, False))
    for name in node.dirs:
        items.append((name, True))
    return sorted(items, key=lambda item: (item[0], item[1]))


def child_has_map(node: Node, name: str, nodes: dict[str, Node]) -> bool:
    rel = f"{node.rel}/{name}" if node.rel else name
    child = nodes.get(rel)
    return bool(child and child.has_map)


def describe_item(name: str, is_dir: bool, has_map: bool) -> str:
    if is_dir:
        if has_map:
            return "Subpasta com mapa secundário local."
        return "Subpasta do projeto."
    suffix = Path(name).suffix.lower()
    descriptions = {
        ".py": "Arquivo Python.",
        ".md": "Documento Markdown.",
        ".json": "Arquivo JSON.",
        ".js": "Arquivo JavaScript.",
        ".mjs": "Arquivo JavaScript.",
        ".ts": "Arquivo TypeScript.",
        ".sh": "Script shell.",
        ".yml": "Configuração YAML.",
        ".yaml": "Configuração YAML.",
        ".txt": "Arquivo de texto.",
        ".css": "Folha de estilos CSS.",
        ".vue": "Componente Vue.",
        ".html": "Página HTML.",
        ".toml": "Configuração TOML.",
        ".ini": "Arquivo de configuração INI.",
    }
    return descriptions.get(suffix, "Arquivo.")


# ---------------------------------------------------------------------------
# Geração/atualização de linhas
# ---------------------------------------------------------------------------
def format_row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def make_row(
    header: list[str],
    path_col: int,
    type_col: int | None,
    desc_col: int | None,
    name: str,
    is_dir: bool,
    has_map: bool,
) -> str:
    cells = ["—"] * len(header)
    path_label = f"{name}/" if is_dir else name
    target = f"{path_label}{MAP_NAME}" if is_dir and has_map else path_label
    cells[path_col] = f"[`{path_label}`]({target})"
    if type_col is not None and type_col < len(cells):
        cells[type_col] = "Pasta" if is_dir else "Arquivo"
    if desc_col is not None and desc_col < len(cells):
        cells[desc_col] = describe_item(name, is_dir, has_map)

    # Colunas especiais usadas por mapas de versões: "Mapa Secundário".
    for index, column in enumerate(header):
        lowered = column.lower()
        if "mapa" in lowered and is_dir and has_map:
            cells[index] = f"[`{path_label}{MAP_NAME}`]({path_label}{MAP_NAME})"
    return format_row(cells)


def build_map_content(node: Node, nodes: dict[str, Node]) -> str:
    if node.rel:
        title = f"# Mapa Secundário — `{node.rel}/`"
        parent = "Voltar ao mapa pai: [`../MAP.md`](../MAP.md)"
        section = f"## Estrutura de `{node.rel}/`"
    else:
        title = "# Mapa Principal do Repositório"
        parent = ""
        section = "## Estrutura Atual da Raiz"

    lines = [title, ""]
    if parent:
        lines.extend([parent, ""])
    lines.extend(
        [
            "> Mapa criado automaticamente por `scripts/update_maps.py`. "
            "Descrições manuais existentes devem ser preservadas nas próximas execuções.",
            "",
            "---",
            "",
            section,
            "",
            "| Caminho | Tipo | Descrição |",
            "|---|---|---|",
        ]
    )
    for name, is_dir in direct_items(node):
        if is_dir and name == PROTECTED_DIR and not node.rel:
            # Referência de alto nível, sem percorrer o conteúdo interno.
            lines.append(f"| [`{name}/`]({name}/{MAP_NAME}) | Pasta | Repositórios de terceiros (**somente leitura**) → **ver [`{name}/{MAP_NAME}`]({name}/{MAP_NAME})**. |")
            continue
        lines.append(
            make_row(
                header=["Caminho", "Tipo", "Descrição"],
                path_col=0,
                type_col=1,
                desc_col=2,
                name=name,
                is_dir=is_dir,
                has_map=child_has_map(node, name, nodes) if is_dir else False,
            )
        )
    return "\n".join(lines) + "\n"


def primary_table(info: MapInfo) -> Table | None:
    return info.tables[0] if info.tables else None


def first_stale_info(node: Node, info: MapInfo) -> tuple[Table, Row] | None:
    for table in info.tables:
        for row in table.rows:
            if row_is_stale(node, row):
                return table, row
    return None


def first_unlisted(node: Node, info: MapInfo) -> tuple[str, bool] | None:
    declared = declared_paths(info)
    for name, is_dir in direct_items(node):
        if not is_covered(name, is_dir, declared):
            return name, is_dir
    return None


def first_missing_map_reference(node: Node, info: MapInfo, nodes: dict[str, Node]) -> str | None:
    map_path = node.path / MAP_NAME
    for name in node.dirs:
        child = nodes.get(f"{node.rel}/{name}" if node.rel else name)
        if not child or not child.has_map:
            continue
        destination = child.path / MAP_NAME
        if not any(link_points_to(map_path, link.target, destination) for link in info.links):
            return name
    return None


def append_missing_item(lines: list[str], node: Node, name: str, is_dir: bool, nodes: dict[str, Node]) -> None:
    has_map = child_has_map(node, name, nodes) if is_dir else False
    info = parse_map(lines)
    table = primary_table(info)
    if table is None:
        lines.extend(
            [
                "",
                "| Caminho | Tipo | Descrição |",
                "|---|---|---|",
                make_row(["Caminho", "Tipo", "Descrição"], 0, 1, 2, name, is_dir, has_map),
            ]
        )
        return
    lines.insert(
        table.end,
        make_row(table.header, table.path_col, table.type_col, table.desc_col, name, is_dir, has_map),
    )


def ensure_map_reference(lines: list[str], node: Node, name: str, nodes: dict[str, Node]) -> None:
    info = parse_map(lines)
    target = f"{name}/{MAP_NAME}"
    for table in info.tables:
        for row in table.rows:
            if row.path == name:
                cells = list(row.cells)
                cells[table.path_col] = f"[`{name}/`]({target})"
                lines[row.line_index] = format_row(cells)
                return
    append_missing_item(lines, node, name, True, nodes)


def apply_map_update(node: Node, nodes: dict[str, Node]) -> bool:
    map_path = node.path / MAP_NAME
    original = map_path.read_text(encoding="utf-8")
    lines = original.splitlines()
    changed = False

    while True:
        info = parse_map(lines)

        stale = first_stale_info(node, info)
        if stale is not None:
            _, row = stale
            del lines[row.line_index]
            changed = True
            continue

        missing_item = first_unlisted(node, info)
        if missing_item is not None:
            append_missing_item(lines, node, missing_item[0], missing_item[1], nodes)
            changed = True
            continue

        missing_reference = first_missing_map_reference(node, info, nodes)
        if missing_reference is not None:
            ensure_map_reference(lines, node, missing_reference, nodes)
            changed = True
            continue

        break

    updated = "\n".join(lines).rstrip("\n") + "\n"
    if updated != original:
        map_path.write_text(updated, encoding="utf-8")
        return True
    return changed


# ---------------------------------------------------------------------------
# Verificação
# ---------------------------------------------------------------------------
@dataclass
class Problems:
    missing_maps: list[str] = field(default_factory=list)
    unlisted: list[str] = field(default_factory=list)
    stale_entries: list[str] = field(default_factory=list)
    broken_links: list[str] = field(default_factory=list)
    missing_references: list[str] = field(default_factory=list)

    def has_any(self) -> bool:
        return any(
            [
                self.missing_maps,
                self.unlisted,
                self.stale_entries,
                self.broken_links,
                self.missing_references,
            ]
        )


def collect_problems(nodes: dict[str, Node]) -> Problems:
    problems = Problems()
    parsed_cache: dict[str, MapInfo] = {}

    def get_info(node: Node) -> MapInfo:
        key = node.label
        if key not in parsed_cache:
            lines = (node.path / MAP_NAME).read_text(encoding="utf-8").splitlines()
            parsed_cache[key] = parse_map(lines)
        return parsed_cache[key]

    for node in nodes.values():
        if not node.protected:
            if node.needs_map and not node.has_map:
                problems.missing_maps.append(node.label)
            if node.has_map:
                info = get_info(node)
                for table in info.tables:
                    for row in table.rows:
                        if row_is_stale(node, row):
                            problems.stale_entries.append(f"{node.label}: {row.path}")
                declared = declared_paths(info)
                for name, is_dir in direct_items(node):
                    if not is_covered(name, is_dir, declared):
                        problems.unlisted.append(f"{node.label}: {name}{'/' if is_dir else ''}")
                map_path = node.path / MAP_NAME
                for link in info.links:
                    if resolve_link(map_path, link.target) is None:
                        continue
                    resolved = resolve_link(map_path, link.target)
                    if resolved is not None and not resolved.exists():
                        problems.broken_links.append(f"{node.label}: {link.target}")

        if node.rel and node.has_map:
            parent_rel = posixpath.dirname(node.rel)
            parent = nodes.get(parent_rel)
            if parent and parent.has_map and not parent.protected:
                parent_map = parent.path / MAP_NAME
                destination = node.path / MAP_NAME
                info = get_info(parent)
                if not any(link_points_to(parent_map, link.target, destination) for link in info.links):
                    problems.missing_references.append(f"{parent.label}: {node.rel}/{MAP_NAME}")

    return problems


def print_problems(problems: Problems) -> None:
    print("Divergências encontradas nos mapas:")
    if problems.missing_maps:
        print("- MAP.md ausente:")
        for item in problems.missing_maps:
            print(f"  - {item}")
    if problems.unlisted:
        print("- Itens presentes em disco e não listados no MAP.md da pasta:")
        for item in problems.unlisted:
            print(f"  - {item}")
    if problems.stale_entries:
        print("- Entradas no MAP.md sem item correspondente em disco:")
        for item in problems.stale_entries:
            print(f"  - {item}")
    if problems.broken_links:
        print("- Links quebrados:")
        for item in problems.broken_links:
            print(f"  - {item}")
    if problems.missing_references:
        print("- Mapas secundários sem referência no MAP.md da pasta pai:")
        for item in problems.missing_references:
            print(f"  - {item}")


# ---------------------------------------------------------------------------
# Comandos
# ---------------------------------------------------------------------------
def run_check(nodes: dict[str, Node]) -> int:
    problems = collect_problems(nodes)
    if problems.has_any():
        print_problems(problems)
        return 1
    print("Mapas sincronizados: nenhuma divergência encontrada.")
    return 0


def run_write(nodes: dict[str, Node]) -> int:
    created: list[str] = []
    updated: list[str] = []

    # Cria mapas faltantes das pastas mais profundas para as mais rasas.
    ordered = sorted(nodes.values(), key=lambda node: node.rel.count("/"), reverse=True)
    for node in ordered:
        if node.protected or not node.needs_map or node.has_map:
            continue
        map_path = node.path / MAP_NAME
        map_path.write_text(build_map_content(node, nodes), encoding="utf-8")
        node.has_map = True
        created.append(node.label)

    # Atualiza mapas existentes (inclusive os recém-criados).
    for node in nodes.values():
        if node.protected or not node.has_map:
            continue
        if apply_map_update(node, nodes):
            updated.append(node.label)

    if created:
        print("MAP.md criados:")
        for item in created:
            print(f"  - {item}/{MAP_NAME}" if item != "." else f"  - {MAP_NAME}")
    if updated:
        print("MAP.md atualizados:")
        for item in updated:
            print(f"  - {item}/{MAP_NAME}" if item != "." else f"  - {MAP_NAME}")
    if not created and not updated:
        print("Nenhuma alteração necessária nos mapas.")

    return run_check(nodes)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verifica e atualiza os arquivos MAP.md do repositório.",
    )
    parser.add_argument("--root", default=".", help="Raiz do repositório (padrão: .)")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="Somente verifica divergências (exit 1).")
    action.add_argument("--write", action="store_true", help="Cria/atualiza os MAP.md necessários.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"Erro: a raiz informada não é um diretório: {root}", file=sys.stderr)
        return 2

    nodes = scan_repository(root)
    if args.check:
        return run_check(nodes)
    return run_write(nodes)


if __name__ == "__main__":
    raise SystemExit(main())
