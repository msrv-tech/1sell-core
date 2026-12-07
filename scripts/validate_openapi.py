import argparse
from pathlib import Path

import yaml


CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"


def references(document):
    if isinstance(document, dict):
        if "$ref" in document:
            yield document["$ref"]
        for value in document.values():
            yield from references(value)
    elif isinstance(document, list):
        for value in document:
            yield from references(value)


def main():
    parser = argparse.ArgumentParser(description="Validate Core OpenAPI and its local schema files")
    parser.add_argument("source", nargs="?", type=Path, default=CONTRACTS / "http/core.openapi.yaml")
    source = parser.parse_args().source.resolve()
    root = source.parent.parent if source.parent.name == "http" else source.parent
    spec = yaml.safe_load(source.read_bytes())
    if not isinstance(spec, dict) or spec.get("openapi") != "3.0.3" or not spec.get("info", {}).get("version"):
        parser.error(f"Expected a versioned OpenAPI 3.0.3 document at {source}")
    visited = {source}
    pending = [(source, spec)]
    while pending:
        path, document = pending.pop()
        for reference in references(document):
            filename = reference.partition("#")[0]
            if not filename:
                continue
            schema = (path.parent / filename).resolve()
            if not schema.is_relative_to(root) or not schema.is_file():
                parser.error(f"Invalid local reference {reference!r} in {path}")
            if schema not in visited:
                visited.add(schema)
                pending.append((schema, yaml.safe_load(schema.read_bytes())))
    print(f"Core OpenAPI {spec['info']['version']} verified ({len(visited)} documents)")


if __name__ == "__main__":
    main()
