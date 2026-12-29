"""Read the shell examples for one workflow in the tool exchange guide."""
import re


def shell_examples(plugin, heading):
    guide = (plugin / "references/tool-exchange.md").read_text(encoding="utf-8")
    _, marker, rest = guide.partition(f"\n## {heading}\n")
    if not marker:
        raise AssertionError(f"Missing tool exchange section: {heading}")
    section = rest.partition("\n## ")[0]
    return re.findall(r"^```sh\n(.*?)^```$", section, re.M | re.S)
