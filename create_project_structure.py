from pathlib import Path


DIRECTORIES = (
    "config",
    "data/processed",
    "data/raw",
    "data/staging",
    "logs",
    "notebooks",
    "reports",
    "sql/analysis",
    "sql/schema",
    "sql/staging",
    "sql/transformations",
    "src/extraction",
    "src/transformation",
    "tests",
)


def main() -> None:
    project_root = Path(__file__).resolve().parent
    for directory in DIRECTORIES:
        (project_root / directory).mkdir(parents=True, exist_ok=True)
    print(f"Project structure created in {project_root}")


if __name__ == "__main__":
    main()
