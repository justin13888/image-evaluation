"""Put a study together, run it, watch it, and take the report with you.

    uv run marimo run notebooks/studio.py

A run is an ordinary ``./bench run``: it goes on when this page is closed, and can be
continued from the command line. Every number comes from ``bench_lib.analysis.tables``;
nothing is computed here."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full", app_title="Codec studio")


@app.cell
def _():
    import html
    import json
    import os
    import signal
    import subprocess
    import sys
    import time
    from datetime import datetime
    from pathlib import Path
    from typing import get_args

    import marimo as mo

    ROOT = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)  # Paths in a study start here.

    from bench_lib.analysis import tables
    from bench_lib.catalog.model import ImageFormat, Operation
    from bench_lib.catalog.registry import CODECS
    from bench_lib.catalog.settings import AnySettings
    from bench_lib.datasets.registry import datasets
    from bench_lib.execution.rundir import RunDir
    from bench_lib.study.core import core
    from bench_lib.study.model import Series, Study, Timing

    CLASSES = {
        cls.model_fields["codec"].default: cls
        for cls in get_args(get_args(AnySettings)[0])
    }
    return (
        CLASSES,
        CODECS,
        ImageFormat,
        Operation,
        Path,
        RunDir,
        Series,
        Study,
        Timing,
        core,
        datasets,
        datetime,
        html,
        json,
        mo,
        os,
        signal,
        subprocess,
        sys,
        tables,
        time,
    )


@app.cell
def _(mo):
    mo.md("""
    # Codec studio

    Pick what to measure, start it, and watch the tables fill. Results stay in
    `results/`. Stopping loses nothing: start the same run again and it goes on.
    """)
    return


@app.cell
def _(mo):
    get_added, set_added = mo.state(())
    get_run, set_run = mo.state(None)
    get_problem, set_problem = mo.state("")
    get_stopping, set_stopping = mo.state(None)
    return (
        get_added,
        get_problem,
        get_run,
        get_stopping,
        set_added,
        set_problem,
        set_run,
        set_stopping,
    )


@app.cell
def _(Path, mo):
    saved = sorted((str(p) for p in Path("results").glob("*/study.json")), reverse=True)
    start_from = mo.ui.dropdown(
        ["The core study", *saved], value="The core study", label="Start from"
    )
    start_from
    return (start_from,)


@app.cell
def _(Path, Study, core, start_from):
    base = (
        core()
        if start_from.value == "The core study"
        else Study.load(Path(start_from.value))
    )
    return (base,)


@app.cell
def _(base, datasets, get_added, mo):
    offered = {s.name: s for s in (*base.encoders, *get_added())}
    dataset = mo.ui.dropdown(sorted(datasets()), value=base.dataset, label="Photos")
    photos = mo.ui.number(0, 1000, value=base.photos or 0, label="How many (0: all)")
    limit = mo.ui.number(
        0.1, 3600, step=0.1, value=base.limit_s, label="Most seconds per encode"
    )
    timing = mo.ui.dropdown(
        {"No": None, "Usual settings": "usual", "Every setting": "all"},
        value="No",
        label="Measure speed (needs a quiet machine)",
    )
    quick = mo.ui.checkbox(label="Fewer settings")
    encoders = mo.ui.multiselect(
        list(offered),
        value=[s.name for s in get_added()] or list(offered)[:3],
        label="Encoders",
        full_width=True,
    )
    decoders = mo.ui.multiselect(
        list(base.decoders), value=[], label="Decoders", full_width=True
    )
    mo.vstack(
        [
            mo.hstack(
                [dataset, photos, limit, timing, quick], justify="start", wrap=True
            ),
            encoders,
            decoders,
        ]
    )
    return dataset, decoders, encoders, limit, offered, photos, quick, timing


@app.cell
def _(CODECS, Operation, mo):
    codec = mo.ui.dropdown(
        [
            c.name
            for c in CODECS.values()
            if c.format and c.operation == Operation.ENCODE
        ],
        value="libjpeg-turbo-encode",
        label="Encoder",
    )
    return (codec,)


@app.cell
def _(CLASSES, CODECS, codec, mo):
    # One control for every setting that the encoder's program says it has.
    def control(setting):
        about = CLASSES[codec.value].model_fields[setting.name].description or ""
        if setting.kind in ("bool", "choice"):
            values = setting.choices or ("true", "false")
            return mo.ui.dropdown(list(values), label=f"`{setting.name}` {about}")
        limits = f"{setting.min:g} to {setting.max:g}"
        return mo.ui.text(placeholder=limits, label=f"`{setting.name}` {about}")

    known = CODECS[codec.value].settings
    controls = mo.ui.dictionary({s.name: control(s) for s in known})
    axis = mo.ui.dropdown([s.name for s in known], label="Vary")
    values = mo.ui.text(placeholder="50, 70, 90", label="over, easiest first")
    lossless = mo.ui.checkbox(label="Is lossless")
    called = mo.ui.text(value=f"{codec.value}@mine", label="Name")
    return axis, called, controls, known, lossless, values


@app.cell
def _(
    CLASSES,
    Series,
    axis,
    called,
    codec,
    controls,
    get_added,
    json,
    known,
    lossless,
    mo,
    set_added,
    set_problem,
    values,
):
    def typed(name, text):
        """A choice stays text, even if it looks like a number."""
        setting = next(s for s in known if s.name == name)
        return text if setting.kind == "choice" else json.loads(text)

    def add(_):
        try:
            series = made()
        except ValueError as error:  # also pydantic's and json's
            set_problem(str(error))
            return
        set_problem("")
        others = tuple(s for s in get_added() if s.name != series.name)
        set_added((*others, series))

    def made():
        given = {name: typed(name, t) for name, t in controls.value.items() if t}
        varied = (
            [typed(axis.value, v.strip()) for v in values.value.split(",") if v.strip()]
            if axis.value
            else []
        )
        if varied:
            given.setdefault(axis.value, varied[len(varied) // 2])
            if given[axis.value] not in varied:
                varied.append(given[axis.value])
        return Series(
            name=called.value,
            settings=CLASSES[codec.value](**given),
            axis=axis.value if varied else None,
            values=tuple(varied),
            lossless=lossless.value,
            role="variant",
        )

    # marimo only listens to controls that have a global name.
    add_button = mo.ui.button(label="Add", on_click=add)
    mo.accordion(
        {
            "Add an encoder with your own settings": mo.vstack(
                [
                    codec,
                    mo.md("What you leave empty is up to the library."),
                    controls.vstack(),
                    mo.hstack(
                        [axis, values, lossless, called], justify="start", wrap=True
                    ),
                    add_button,
                ]
            )
        }
    )
    return


@app.cell
def _(get_problem, mo):
    mo.stop(not get_problem())
    mo.callout(mo.plain_text(get_problem()), kind="danger")
    return


@app.cell
def _(
    CODECS,
    Timing,
    base,
    dataset,
    decoders,
    encoders,
    limit,
    mo,
    offered,
    photos,
    quick,
    timing,
):
    def chosen():
        kept = [s for name, s in offered.items() if name in encoders.value]
        names = {s.name for s in kept}
        # What a skipped series would have been compared with may not be here.
        kept = [
            s if s.harder_than in names else s.model_copy(update={"harder_than": None})
            for s in kept
        ]
        formats = {CODECS[name].format for name in decoders.value}
        study = type(base)(
            name="custom",
            dataset=dataset.value,
            photos=photos.value or None,
            encoders=tuple(kept),
            decoders=tuple(decoders.value),
            inputs=tuple(i for i in base.inputs if i.made_by.format in formats),
            limit_s=limit.value,
            timing=Timing(which=timing.value) if timing.value else None,
        )
        return study.quick() if quick.value else study

    mo.stop(not (encoders.value or decoders.value), mo.md("Pick something to measure."))
    study = chosen()
    mo.md(
        f"**{sum(len(s.points) for s in study.encoders)}** settings of "
        f"**{len(study.encoders)}** encoders per photo, and "
        f"**{len(study.decoders)}** decoders."
    )
    return (study,)


@app.cell
def _(
    Path,
    datetime,
    get_stopping,
    mo,
    os,
    set_run,
    set_stopping,
    signal,
    study,
    subprocess,
    sys,
    time,
):
    def process(folder):
        """The run that works on this folder now, if one does."""
        file = Path(folder) / "studio.pid"
        if not file.exists():
            return None
        pid = int(file.read_text())
        try:
            # Its parent may be this notebook, which has to collect it when it ends.
            os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            pass
        command = Path(f"/proc/{pid}/cmdline")
        try:
            return pid if str(folder) in command.read_text() else None
        except OSError:
            return None

    def launch(folder):
        folder = Path(folder)
        # It may still be stopping: that takes as long as what was being measured.
        while (pid := process(folder)) and pid == get_stopping():
            time.sleep(0.5)
        if pid:
            return
        command = [sys.executable, "bench", "run"]
        command += ["--study", str(folder / "study.json"), "--output", str(folder)]
        with open(folder / "studio.log", "a") as log:
            started = subprocess.Popen(
                command, stdout=log, stderr=log, start_new_session=True
            )
        (folder / "studio.pid").write_text(str(started.pid))
        set_run(str(folder))

    def stop(folder):
        if pid := process(folder):
            os.kill(pid, signal.SIGINT)
            set_stopping(pid)

    def begin(_):
        folder = Path(f"results/{datetime.now():%Y%m%d-%H%M%S}-{name.value}")
        folder.mkdir(parents=True)
        study.save(folder / "study.json")
        launch(folder)

    start_button = mo.ui.button(label="Start", kind="success", on_click=begin)
    name = mo.ui.text(value="study", label="Name of the run")
    mo.hstack(
        [name, start_button],
        justify="start",
    )
    return launch, process, stop


@app.cell
def _(Path, get_run, mo, set_run):
    runs = sorted(
        (str(p.parent) for p in Path("results").glob("*/study.json")), reverse=True
    )
    picked = get_run() if get_run() in runs else None
    opened = mo.ui.dropdown(runs, value=picked, label="Run", on_change=set_run)
    refresh = mo.ui.refresh(["2s", "10s", "1m"], default_interval="10s")
    mo.vstack([mo.md("## Results"), mo.hstack([opened, refresh], justify="start")])
    return opened, refresh


@app.cell
def _(launch, mo, opened, stop):
    mo.stop(not opened.value)
    continue_button = mo.ui.button(
        label="Continue", on_click=lambda _: launch(opened.value)
    )
    stop_button = mo.ui.button(
        label="Stop", kind="danger", on_click=lambda _: stop(opened.value)
    )
    mo.hstack([continue_button, stop_button], justify="start")
    return


@app.cell
def _(Path, RunDir, get_stopping, mo, opened, process, refresh):
    refresh.value  # runs this cell again
    mo.stop(not opened.value)
    folder = Path(opened.value)
    done, total = RunDir(folder).progress()
    # The manifest is written once everything is built and planned.
    begun = (folder / "manifest.json").exists()
    pid = process(folder)
    running = pid is not None
    finished = begun and done >= total and not running
    log = folder / "studio.log"
    state = "Finished" if finished else "Stopped"
    if running:
        state = "Stopping" if pid == get_stopping() else "Running"
    last = log.read_text().splitlines()[-8:] if log.exists() else []
    mo.vstack(
        [
            mo.md(f"**{state}**: {done} of {total or '?'} measurements."),
            mo.accordion({"Log": mo.plain_text("\n".join(last))}),
        ]
    )
    return begun, done, finished, folder, total


@app.cell
def _(begun, folder, mo, tables):
    mo.stop(not begun)
    rows = tables.load(folder, unfinished=True)
    lossy = list(dict.fromkeys(p["encoder"] for p in tables.rate_distortion(rows)))
    drawn = mo.ui.multiselect(
        lossy, value=lossy[:8], max_selections=8, label="Draw", full_width=True
    )
    drawn if lossy else None
    return drawn, rows


@app.cell
def _(ImageFormat, drawn, html, rows, tables):
    # The colours of the site, in its order.
    COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")  # fmt: skip
    WIDTH, HEIGHT, LEFT, BOTTOM = 720, 380, 48, 44

    def chart(points, title):
        """Size against quality, averaged over the photos. Up and left is better."""
        widest = max(p["bpp"] for p in points) * 1.05
        # Very bad quality is negative.
        lowest = min(0, *(p["ssimulacra2"] // 20 * 20 for p in points))

        def place(p):
            x = LEFT + (WIDTH - LEFT - 12) * p["bpp"] / widest
            span = (100 - p["ssimulacra2"]) / (100 - lowest)
            return x, 12 + (HEIGHT - BOTTOM - 12) * span

        parts = []
        for score in range(int(lowest), 101, 20):
            y = place({"bpp": 0, "ssimulacra2": score})[1]
            parts.append(
                f'<line x1="{LEFT}" x2="{WIDTH - 12}" y1="{y}" y2="{y}" stroke="#e1e4e7"/>'
            )
            parts.append(
                f'<text x="{LEFT - 8}" y="{y + 4}" text-anchor="end">{score}</text>'
            )
        for step in range(5):
            bpp = widest * step / 4
            x = place({"bpp": bpp, "ssimulacra2": 0})[0]
            parts.append(
                f'<text x="{x}" y="{HEIGHT - 26}" text-anchor="middle">{bpp:.2g}</text>'
            )
        parts.append(
            f'<text x="{WIDTH / 2}" y="{HEIGHT - 6}" text-anchor="middle">bits per pixel</text>'
        )
        legend = []
        for encoder in dict.fromkeys(p["encoder"] for p in points):
            colour = COLOURS[list(drawn.value).index(encoder)]
            own = [p for p in points if p["encoder"] == encoder]
            line = " ".join("{:.1f},{:.1f}".format(*place(p)) for p in own)
            parts.append(
                f'<polyline points="{line}" fill="none" stroke="{colour}" stroke-width="2"/>'
            )
            for p in own:
                x, y = place(p)
                tip = f"{encoder}, {p['setting']}: {p['bpp']:.3g} bpp, SSIMULACRA2 {p['ssimulacra2']:.1f}"
                parts.append(
                    f'<g><title>{html.escape(tip)}</title><circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="transparent"/>'
                    f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{colour}" stroke="#fff" stroke-width="2"/></g>'
                )
            legend.append(
                f'<span style="margin-right:1rem"><span style="display:inline-block;width:12px;height:12px;'
                f'border-radius:3px;background:{colour}"></span> {html.escape(encoder)}</span>'
            )
        return (
            f"<figure style='margin:0;background:#fff;color:#14171a;padding:.75rem'><figcaption><b>{html.escape(title)}</b><br>{''.join(legend)}</figcaption>"
            f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" style="max-width:{WIDTH}px;width:100%" '
            f'font-size="12" fill="#565d66" role="img">{"".join(parts)}</svg></figure>'
        )

    def charts():
        points = [
            p
            for p in tables.rate_distortion(rows)
            if p["photo"] == "all" and p["encoder"] in drawn.value
        ]
        by_format = {f: [p for p in points if p["format"] == f] for f in ImageFormat}
        return [
            chart(
                found, f"{fmt.upper()}: SSIMULACRA2 against size, average of the photos"
            )
            for fmt, found in by_format.items()
            if found
        ]

    pictures = charts()
    return (pictures,)


@app.cell
def _(done, finished, folder, html, pictures, rows, tables, total):
    TITLES = {
        "sizes": "Size at equal quality",
        "lossless": "Lossless encoders",
        "speed": "Speed and memory",
        "decoders": "Decoders",
        "codecs": "What was measured",
    }

    def table(content):
        if not content:
            return "<p>Nothing to show.</p>"

        def cell(value):
            if value is None:
                return "–"
            text = f"{value:.4g}" if isinstance(value, float) else str(value)
            return html.escape(text)

        head = "".join(f"<th>{html.escape(c)}</th>" for c in content[0])
        body = "".join(
            "<tr>" + "".join(f"<td>{cell(v)}</td>" for v in row.values()) + "</tr>"
            for row in content
        )
        return f'<div style="overflow:auto;max-height:32rem"><table><tr>{head}</tr>{body}</table></div>'

    def everything():
        study = tables.study_of(folder)
        machine = tables.RunDir(folder).manifest()
        note = (
            ""
            if finished
            else f"<p><b>Unfinished: {done} of {total} measurements.</b> Everything here can still change.</p>"
        )
        count = len({r["source_path"] for r in rows})
        intro = (
            f"{note}<p>{count} photos of {html.escape(study.dataset)}, at most "
            f"{study.limit_s:g} s per encode or decode. Measured on "
            f"{html.escape(machine['cpu'])}. "
            "Negative percentages mean smaller files.</p>"
        )
        parts = {"Summary": intro}
        if pictures:
            parts["Size and quality"] = "".join(pictures)
        for name, title in TITLES.items():
            parts[title] = table(tables.make(folder, name, unfinished=True))
        return parts

    parts = everything()
    return (parts,)


@app.cell
def _(folder, html, mo, parts):
    STYLE = (
        "body{font:15px system-ui;margin:2rem auto;max-width:75rem;padding:0 1rem;color:#14171a}"
        "table{border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid #e1e4e7;"
        "padding:.3rem .6rem;text-align:left}"
    )
    body = "".join(
        f"<h2>{html.escape(t)}</h2>{content}" for t, content in parts.items()
    )
    report = (
        f"<!doctype html><meta charset=utf-8><title>{html.escape(folder.name)}</title>"
        f"<style>{STYLE}</style><h1>{html.escape(folder.name)}</h1>{body}"
    )
    mo.vstack(
        [
            mo.ui.tabs({title: mo.Html(content) for title, content in parts.items()}),
            mo.download(
                report.encode(),
                filename=f"{folder.name}.html",
                label="Download the report",
            ),
        ]
    )
    return (report,)


if __name__ == "__main__":
    app.run()
