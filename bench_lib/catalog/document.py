"""Writes ``docs/codecs.md`` and ``docs/tunables.md`` from the catalog."""

from bench_lib.catalog.generate import description, values
from bench_lib.catalog.model import Codec, ImageFormat, Operation, Project
from bench_lib.catalog.references import REFERENCE_DECODERS, USUAL_ENCODERS
from bench_lib.catalog.registry import PROJECTS

NOTICE = "<!-- Written by ./bench docs from implementations/*/*/. Do not edit. -->\n"
TITLES = {
    ImageFormat.JPEG: "JPEG",
    ImageFormat.PNG: "PNG",
    ImageFormat.WEBP: "WebP",
    ImageFormat.AVIF: "AVIF",
    ImageFormat.JXL: "JPEG XL",
}


def _row(*cells: str) -> str:
    return "| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |"


def _table(columns: list[str], rows: list[list[str]]) -> list[str]:
    return [_row(*columns), _row(*["---"] * len(columns)), *(_row(*r) for r in rows)]


def _source(source: str) -> str:
    """A web page, or a file in the library's own source."""
    return f"<{source}>" if source.startswith("https://") else f"`{source}`"


def _of(format: ImageFormat) -> list[Project]:
    return [p for p in PROJECTS.values() if p.format == format]


def codecs() -> str:
    out = [
        "# Codecs\n",
        NOTICE,
        "Every codec runs on one thread and is built from source with the same "
        "compiler options. *Threads* says whether it could use more.\n",
    ]
    for format, title in TITLES.items():
        out.append(f"## {title}\n")
        yardsticks = {REFERENCE_DECODERS[format], USUAL_ENCODERS[format]}
        rows = []
        for p in _of(format):
            does = [
                f"`{c.name}`" + (" (reference)" if c.name in yardsticks else "")
                for c in p.codecs
            ]
            built = [f"{lib.shown} ({lib.license})" for lib in p.libraries]
            rows.append(
                [p.about, "<br>".join(does), "<br>".join(built), p.language, p.threads]
            )
        columns = ["About", "Programs", "Built from", "Language", "Threads"]
        out += [*_table(columns, rows), ""]
    claims = [
        [p.name, ", ".join(f"{k}={v}" for k, v in t.when.items()) or "always"]
        + [t.metric, _source(t.source)]
        for p in PROJECTS.values()
        for t in p.tuned_on
    ]
    out += [
        "## What encoders are tuned for\n",
        "An encoder does well on the metric it was tuned with. This is what the "
        "authors say.\n",
        *_table(["Codec", "With", "Tuned for", "Source"], claims),
        "",
        "## What authors recommend for photos\n",
        "Each is measured as its own series. Encoders that are not listed recommend "
        "nothing beyond their defaults.\n",
    ]
    advice = [
        [r.encoder, ", ".join(f"{k}={v}" for k, v in r.settings.items())]
        + [r.says, _source(r.source)]
        for p in PROJECTS.values()
        for r in p.recommended
    ]
    out += _table(["Encoder", "Settings", "They say", "Source"], advice)
    return "\n".join(out) + "\n"


def _settings_of(codec: Codec) -> list[str]:
    rows = [[f"`{s.name}`", values(s), description(codec, s)] for s in codec.settings]
    return [f"### {codec.name}\n", *_table(["Setting", "Values", "What it does"], rows)]


def settings() -> str:
    out = [
        "# Settings\n",
        NOTICE,
        "What each codec can be set to, in the words of its authors where they "
        "describe it. A setting that is not given is left to the library. Settings "
        "that are left out are listed with the reason.\n",
    ]
    for format, title in TITLES.items():
        out.append(f"## {title}\n")
        for p in _of(format):
            for codec in p.codecs:
                if codec.settings:
                    out += [*_settings_of(codec), ""]
            if p.excluded:
                rows = [[f"`{name}`", why] for name, why in p.excluded.items()]
                out += [f"Left out of {p.name}:\n", *_table(["Upstream", "Why"], rows)]
                out.append("")
        plain = [
            f"`{c.name}`"
            for p in _of(format)
            for c in p.codecs
            if not c.settings and c.operation == Operation.DECODE
        ]
        if plain:
            out += [f"Nothing to set: {', '.join(plain)}.", ""]
    return "\n".join(out).rstrip() + "\n"
