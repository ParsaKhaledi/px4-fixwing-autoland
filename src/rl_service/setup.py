"""ament_python setup for the RL landing service."""

from glob import glob

from setuptools import setup

setup(
    name="rl_service",
    version="0.1.0",
    packages=["rl_service"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/rl_service"]),
        ("share/rl_service", ["package.xml"]),
        # Policy artifacts ship with the package; RL_POLICY_DIR can point elsewhere.
        ("share/rl_service/policies/baseline_v1", glob("policies/baseline_v1/*.json")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="ParsaKhaledi",
    description="RL landing service: loads a hashed policy artifact and flies it via the mission RL interface",
    license="Apache-2.0",
    entry_points={"console_scripts": ["rl_service_node = rl_service.node:main"]},
)
