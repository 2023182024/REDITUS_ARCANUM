"""Install Pico2D without its desktop-only PySDL2-DLL dependency."""

from pythonforandroid.recipe import PythonRecipe


class Pico2DRecipe(PythonRecipe):
    version = "1.5.1"
    url = (
        "https://files.pythonhosted.org/packages/87/10/"
        "afc5b6418aa07b0cd69941bcf6dbbd7604d9061e944f922af50495bea1ef/"
        "pico2d-1.5.1.tar.gz"
    )
    site_packages_name = "pico2d"
    depends = ["python3"]
    setup_extra_args = ["--no-deps"]


recipe = Pico2DRecipe()
