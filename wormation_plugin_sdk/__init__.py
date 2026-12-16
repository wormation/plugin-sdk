"""Build tools can import this module without a running component."""


def wit_path():
    """Return the directory installed by pip for componentize-py."""
    from importlib.resources import files

    return files(__name__).joinpath("wit")
