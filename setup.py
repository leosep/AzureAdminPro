from pathlib import Path

from setuptools import setup, find_packages

requirements = [
    line.strip()
    for line in (Path(__file__).parent / "requirements.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("#")
]

setup(
    name="azureadmin",
    version="1.0.0",
    description="Complete Azure resource management via menu-driven CLI",
    author="Azure Admin Pro",
    packages=find_packages(),
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "azureadmin=src.main:main",
        ],
    },
    python_requires=">=3.10",
)
