"""Scale a Gazebo SDF model document under geometric similarity."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from scripts.model_scale.contract import ScaleFactors, factors_for

# xyz is a joint/axis direction in this model, not a length.
_LENGTH_VECTOR_TAGS = frozenset({"pose", "size", "cp"})
_LENGTH_SCALAR_TAGS = frozenset({"radius", "length"})
_INERTIA_TAGS = frozenset({"ixx", "ixy", "ixz", "iyy", "iyz", "izz"})
_UNCHANGED_TAGS = frozenset(
    {
        "cla",
        "cda",
        "cma",
        "a0",
        "alpha_stall",
        "cla_stall",
        "cda_stall",
        "cma_stall",
        "air_density",
        "maxRotVelocity",
        "control_joint_rad_to_cl",
        "p_gain",
        "timeConstantUp",
        "timeConstantDown",
        "momentConstant",
        "rotorDragCoefficient",
        "rollingMomentCoefficient",
        "rotorVelocitySlowdownSim",
        "update_rate",
        "always_on",
        "stddev",
        "mean",
        "dynamic_bias_stddev",
        "dynamic_bias_correlation_time",
        "mu",
        "mu2",
        "lower",
        "upper",
        "damping",
        "friction",
        "spring_reference",
        "spring_stiffness",
    }
)


def scale_sdf_text(sdf_text: str, scale: float) -> str:
    """Return SDF XML with mass/inertia/geometry/aero area/motorConstant scaled for S."""
    factors = factors_for(scale)
    root = ET.fromstring(sdf_text)
    _annotate_mesh_scales(root)
    _scale_element(root, factors)
    _strip_annotations(root)
    return ET.tostring(root, encoding="unicode")


def _local(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


def _annotate_mesh_scales(elem: ET.Element) -> None:
    if _local(elem.tag) == "mesh":
        for child in elem:
            if _local(child.tag) == "scale":
                child.attrib["_scale_parent"] = "mesh"
    for child in elem:
        _annotate_mesh_scales(child)


def _strip_annotations(elem: ET.Element) -> None:
    elem.attrib.pop("_scale_parent", None)
    for child in elem:
        _strip_annotations(child)


def _scale_element(elem: ET.Element, f: ScaleFactors) -> None:
    tag = _local(elem.tag)
    if elem.text and elem.text.strip():
        if tag == "mass":
            elem.text = _fmt(float(elem.text) * f.mass)
        elif tag in _INERTIA_TAGS:
            elem.text = _fmt(float(elem.text) * f.inertia)
        elif tag == "area":
            elem.text = _fmt(float(elem.text) * f.area)
        elif tag == "motorConstant":
            elem.text = _fmt(float(elem.text) * f.thrust)
        elif tag == "max_vel":
            # ODE contact correction speed. Similarity keeps velocities ×√S.
            elem.text = _fmt(float(elem.text) * f.velocity)
        elif tag == "min_depth":
            # Penetration before the contact correction. A length, ×S.
            elem.text = _fmt(float(elem.text) * f.length)
        elif tag == "scale" and elem.attrib.get("_scale_parent") == "mesh":
            elem.text = _scale_vector(elem.text, f.length, all_components=True)
        elif tag in _LENGTH_VECTOR_TAGS:
            # pose: x y z roll pitch yaw — scale translation only.
            all_components = tag != "pose"
            elem.text = _scale_vector(elem.text, f.length, all_components=all_components)
        elif tag in _LENGTH_SCALAR_TAGS:
            elem.text = _fmt(float(elem.text) * f.length)
        elif tag in _UNCHANGED_TAGS:
            pass
    for child in list(elem):
        _scale_element(child, f)


def _scale_vector(text: str, factor: float, *, all_components: bool) -> str:
    parts = text.split()
    out: list[str] = []
    for i, part in enumerate(parts):
        value = float(part)
        if all_components or i < 3:
            value *= factor
        out.append(_fmt(value))
    return " ".join(out)


def _fmt(value: float) -> str:
    return f"{value:.12g}"
