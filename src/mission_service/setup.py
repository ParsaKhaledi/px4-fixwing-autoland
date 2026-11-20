"""ament_python setup for the mission service."""

from setuptools import setup

setup(
    name="mission_service",
    version="0.1.0",
    packages=["mission_service"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/mission_service"]),
        ("share/mission_service", ["package.xml"]),
        ("share/mission_service/config", ["config/mission.yaml"]),
    ],
    install_requires=["setuptools", "pyyaml", "pymavlink"],
    zip_safe=True,
    maintainer="ParsaKhaledi",
    description="PX4 fixed-wing mission service with an RL landing handover",
    license="Apache-2.0",
    entry_points={"console_scripts": ["mission_node = mission_service.node:main"]},
)
