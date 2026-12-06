"""Install Pico2D without its desktop-only PySDL2-DLL dependency."""

from pythonforandroid.recipe import PythonRecipe
from pathlib import Path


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

    def prebuild_arch(self, arch):
        super().prebuild_arch(arch)
        # The 1.5.1 sdist contains README.rst, but setup.py opens README.md.
        source = Path(self.get_build_dir(arch.arch))
        readme = source / "README.md"
        if not readme.exists():
            readme.write_text((source / "README.rst").read_text(encoding="utf-8"), encoding="utf-8")


recipe = Pico2DRecipe()
