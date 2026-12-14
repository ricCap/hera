"""Prototype: add the actor template definitions of an Argo Workflows branch to a released OpenAPI spec.

Usage: actor_overlay.py <base spec URL> <actors branch spec URL> <output file>

Copies the `Actor*` definitions (and any definition they need that the base lacks) and the
properties that reference them (`Template.actor`, `WorkflowSpec.actorGC`, `WorkflowStatus.actors`,
`NodeStatus.actorTask`) from the branch into the base, so the generated models differ from the
released ones only by actor support.
"""

import json
import sys

import requests

PREFIX = "#/definitions/"
NS = "io.argoproj.workflow.v1alpha1."
PROPERTIES = {
    "Template": ["actor"],
    "WorkflowSpec": ["actorGC"],
    "WorkflowStatus": ["actors"],
    "NodeStatus": ["actorTask"],
}


def fetch(url: str) -> dict:
    """Downloads the OpenAPI spec at url."""
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.json()


def refs(node) -> set:
    """Returns the names of the definitions that node references."""
    found = set()
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "$ref" and isinstance(v, str) and v.startswith(PREFIX):
                found.add(v[len(PREFIX) :])
            else:
                found |= refs(v)
    elif isinstance(node, list):
        for v in node:
            found |= refs(v)
    return found


def main() -> None:
    """Writes the base spec with the actor definitions of the branch added."""
    base_url, branch_url, output = sys.argv[1:4]
    base, branch = fetch(base_url), fetch(branch_url)
    base_defs, branch_defs = base["definitions"], branch["definitions"]

    todo = [name for name in branch_defs if name.startswith(NS + "Actor")]
    for definition, props in PROPERTIES.items():
        for prop in props:
            schema = branch_defs[NS + definition]["properties"][prop]
            base_defs[NS + definition].setdefault("properties", {})[prop] = schema
            todo.extend(refs(schema))

    added = []
    while todo:
        name = todo.pop()
        if name in base_defs and not name.startswith(NS + "Actor"):
            continue
        if name in added:
            continue
        base_defs[name] = branch_defs[name]
        added.append(name)
        todo.extend(refs(branch_defs[name]))

    with open(output, "w") as f:
        json.dump(base, f, indent=2)
    print("added definitions:", ", ".join(sorted(n[len(NS) :] if n.startswith(NS) else n for n in added)))


if __name__ == "__main__":
    main()
