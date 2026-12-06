import importlib


def test_layer_packages_import() -> None:
    for layer in ("domain", "application", "adapters", "entrypoints"):
        module = importlib.import_module(f"cricinsights.{layer}")
        assert module.__name__ == f"cricinsights.{layer}"
