from setuptools import setup, find_packages

def parse_requirements(filename):
    with open(filename, "r") as f:
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]

setup(
    name="instagram_scoring_engine",
    version="0.1.0",
    description="Système de scoring multi-dimensionnel pour comptes Instagram",
    author="Ton Nom",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=parse_requirements("requirements.txt"),
    python_requires=">=3.8",
    include_package_data=True,
    entry_points={
        "console_scripts": [
            "calculate_scores=scripts.calculate_scores:main",
            "calibrate_scores=scripts.calibrate_scores:main",
            "validate_scores=scripts.validate_scores:main",
            "optimize_weights=scripts.optimize_weights:main",
            "monitor_scores=scripts.monitor_scores:main",
        ],
    },
)