#!/usr/bin/env python3
"""Check that every YAML file in the repo parses.

Home Assistant and ESPHome tags such as !include, !secret and !lambda are
accepted without being followed. Duplicate keys in one mapping are an error,
because Home Assistant silently keeps only the last one.
"""
import pathlib
import subprocess
import sys

import yaml


class Loader(yaml.SafeLoader):
    pass


def _any_tag(loader, suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


def _mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            continue
        key = loader.construct_object(key_node, deep=True)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        seen.add(key)
    loader.flatten_mapping(node)
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


Loader.add_multi_constructor("!", _any_tag)
Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def main() -> int:
    files = subprocess.run(
        ["git", "ls-files", "*.yaml", "*.yml"], capture_output=True, text=True, check=True
    ).stdout.split("\n")
    bad = 0
    for name in filter(None, files):
        try:
            yaml.load(pathlib.Path(name).read_text(), Loader=Loader)
        except yaml.YAMLError as err:
            print(f"{name}: {err}")
            bad += 1
    print(f"{len([f for f in files if f])} files checked, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
