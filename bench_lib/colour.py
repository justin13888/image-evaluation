"""ICC profiles: build the ones we tag outputs with, and recognise sRGB."""

import io
import struct

import numpy as np
from PIL import Image, ImageCms

Primaries = tuple[tuple[float, float], tuple[float, float], tuple[float, float]]

SRGB: Primaries = ((0.64, 0.33), (0.30, 0.60), (0.15, 0.06))
DISPLAY_P3: Primaries = ((0.680, 0.320), (0.265, 0.690), (0.150, 0.060))
REC2020: Primaries = ((0.708, 0.292), (0.170, 0.797), (0.131, 0.046))
D65 = (0.3127, 0.3290)
_D50_XYZ = np.array([0.9642, 1.0, 0.8249])
_BRADFORD = np.array(
    [[0.8951, 0.2664, -0.1614], [-0.7502, 1.7135, 0.0367], [0.0389, -0.0685, 1.0296]]
)
# The sRGB curve as an ICC parametric curve (type 3): g, a, b, c, d.
_SRGB_CURVE = (2.4, 1 / 1.055, 0.055 / 1.055, 1 / 12.92, 0.04045)


def _xyz(xy: tuple[float, float]) -> np.ndarray:
    x, y = xy
    return np.array([x / y, 1.0, (1 - x - y) / y])


def rgb_to_xyz_d50(primaries: Primaries) -> np.ndarray:
    """Linear RGB (D65 white) to D50 XYZ, the connection space ICC uses."""
    columns = np.column_stack([_xyz(p) for p in primaries])
    white = _xyz(D65)
    to_xyz = columns * np.linalg.solve(columns, white)
    scale = np.diag((_BRADFORD @ _D50_XYZ) / (_BRADFORD @ white))
    return np.linalg.inv(_BRADFORD) @ scale @ _BRADFORD @ to_xyz


def linear_rgb_matrix(source: Primaries, target: Primaries) -> np.ndarray:
    """Linear RGB to linear RGB. All of these spaces share the D65 white."""
    return np.linalg.solve(rgb_to_xyz_d50(target), rgb_to_xyz_d50(source))


def _s15(values) -> bytes:
    return b"".join(struct.pack(">i", round(float(v) * 65536)) for v in values)


def rgb_profile(primaries: Primaries, gamma: float | None, name: str) -> bytes:
    """A minimal v4 matrix profile. ``gamma=None`` means the sRGB curve."""

    def text(value: str) -> bytes:
        raw = value.encode("utf-16-be")
        head = struct.pack(
            ">4sIII2s2sII", b"mluc", 0, 1, 12, b"en", b"US", len(raw), 28
        )
        return head + raw

    if gamma is None:
        curve = struct.pack(">4sIHH", b"para", 0, 3, 0) + _s15(_SRGB_CURVE)
    else:
        curve = struct.pack(">4sIHH", b"para", 0, 0, 0) + _s15([gamma])
    matrix = rgb_to_xyz_d50(primaries)
    tags = {
        b"desc": text(name),
        b"cprt": text("CC0"),
        b"wtpt": b"XYZ \0\0\0\0" + _s15(_D50_XYZ),
        b"rXYZ": b"XYZ \0\0\0\0" + _s15(matrix[:, 0]),
        b"gXYZ": b"XYZ \0\0\0\0" + _s15(matrix[:, 1]),
        b"bXYZ": b"XYZ \0\0\0\0" + _s15(matrix[:, 2]),
        b"rTRC": curve,
        b"gTRC": curve,
        b"bTRC": curve,
    }
    table, body = b"", b""
    start = 128 + 4 + 12 * len(tags)
    for tag, data in tags.items():
        data += b"\0" * (-len(data) % 4)
        table += struct.pack(">4sII", tag, start + len(body), len(data))
        body += data
    header = struct.pack(
        ">I4sI4s4s4s12s4s4sI4s4sQI12s4s44s",
        start + len(body),
        b"\0" * 4,
        0x04300000,
        b"mntr",
        b"RGB ",
        b"XYZ ",
        struct.pack(">6H", 2024, 1, 1, 0, 0, 0),
        b"acsp",
        b"\0" * 4,
        0,
        b"\0" * 4,
        b"\0" * 4,
        0,
        0,
        _s15(_D50_XYZ),
        b"\0" * 4,
        b"\0" * 44,
    )
    return header + struct.pack(">I", len(tags)) + table + body


SRGB_ICC = rgb_profile(SRGB, None, "sRGB")


def is_srgb(icc: bytes) -> bool:
    """Whether a profile means sRGB, judged by what it does to colours rather
    than by its name: many tools embed their own copy of sRGB."""
    levels = np.linspace(0, 255, 9).round().astype("uint8")
    cube = np.stack(np.meshgrid(levels, levels, levels), -1).reshape(27, 27, 3)
    source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
    if source.profile.xcolor_space.strip() != "RGB":
        return False
    converted = ImageCms.profileToProfile(
        Image.fromarray(cube),
        source,
        ImageCms.ImageCmsProfile(io.BytesIO(SRGB_ICC)),
        renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
    )
    return int(np.abs(np.asarray(converted).astype(int) - cube).max()) <= 2
