"""Create an isolated loopback preview from source and a SKU,Name export."""
import argparse
import ast
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def runtime_sources():
    pending = [ROOT / 'server.py']
    seen = set()
    while pending:
        source = pending.pop()
        if source in seen:
            continue
        seen.add(source)
        yield source
        for node in ast.walk(ast.parse(source.read_text(encoding='utf-8'))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                module = ROOT / (name.split('.')[0] + '.py')
                if module.is_file():
                    pending.append(module)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalogue', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    catalogue = args.catalogue.resolve(strict=True)
    destination = args.destination.resolve()
    destination.mkdir()
    for source in runtime_sources():
        shutil.copyfile(source, destination / source.name)
    for directory, files in (
        ('migrations', sorted((ROOT / 'migrations').glob('*.sql'))),
        ('web', [ROOT / 'web' / name for name in ('index.html', 'app.js', 'conversation.js', 'style.css', 'para-officinal-logo.png')]),
    ):
        target = destination / directory
        target.mkdir()
        for source in files:
            shutil.copyfile(source, target / source.name)
    subprocess.run([sys.executable, '-B', 'catalogue.py', str(catalogue)],
                   cwd=destination, check=True)


if __name__ == '__main__':
    main()
