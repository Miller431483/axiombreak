from setuptools import setup, find_packages

setup(
    name="axiombreak",
    version="0.1.1",
    packages=find_packages(exclude=("tests", "tests.*")),
    install_requires=[
        "click>=8.1.0",
        "httpx>=0.25.0",
        "pyyaml>=6.0.0",
        "tabulate>=0.9.0",
        "typing_extensions>=4.8.0",
    ],
    entry_points={
        "console_scripts": [
            "axiombreak=axiombreak.cli:main",
        ],
    },
)
