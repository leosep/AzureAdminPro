from setuptools import setup, find_packages

with open("requirements.txt") as f:
    requirements = f.read().splitlines()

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
