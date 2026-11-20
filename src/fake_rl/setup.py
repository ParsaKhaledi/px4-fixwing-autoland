"""ament_python setup for the fake RL test service."""

from setuptools import setup

setup(
    name="fake_rl",
    version="0.1.0",
    packages=["fake_rl"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/fake_rl"]),
        ("share/fake_rl", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="ParsaKhaledi",
    description="Scripted fake RL service for tests",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "fake_rl_node = fake_rl.node:main",
            "e2e_grader = fake_rl.grader_node:main",
        ]
    },
)
