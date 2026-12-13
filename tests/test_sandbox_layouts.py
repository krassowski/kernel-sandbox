"""Folders that a sandboxed kernel must not get, and the paths that the macOS profile names.

A notebook's folder is mounted read-write as a whole. A folder that holds the cache folder of the
sandboxed kernels, or that lies inside Jupyter's runtime folder, would give its kernel a folder that
other kernels write or read their keys from: the provisioner refuses both, as it refuses a folder that
holds the runtime folder. On macOS the profile names paths, and no descriptor keeps a folder: it names
the paths as the provisioner checked them, so that a link put in a folder's place after the check
gives the kernel nothing.

A cache folder that is the home folder or the user's cache folder is refused, since every sandboxed
kernel writes it. Each notebook's folder has a cache of its own inside it.
When the home folder is a link, the folders above its real place are refused as a notebook's folder.

The setting `read_only` does not show the home folder or `/tmp` to the kernel, even when it lists
them.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from jupyter_client import MultiKernelManager
from jupyter_client.kernelspec import KernelSpecManager
from traitlets.config import Config

from kernel_sandbox import SandboxUnavailable, seatbelt
from kernel_sandbox.policy import Policy
from kernel_sandbox.provisioner import repository_of

from .test_sandbox import KERNELS, NAME, folders, linux, posix, provisioner
from .test_sandbox_folder import binds_in, prepared


def manager(**settings):
    spec = KernelSpecManager(kernel_dirs=[str(KERNELS)])
    return MultiKernelManager(kernel_spec_manager=spec, config=Config({"SandboxProvisioner": settings}))


def test_refuses_a_notebooks_folder_that_holds_the_cache_folder_of_sandboxed_kernels(tmp_path, monkeypatch):
    # Every sandboxed kernel writes the cache folder: a kernel whose folder holds it can put a link in its place.
    monkeypatch.setenv("JUPYTER_RUNTIME_DIR", str(tmp_path / "runtime"))
    project = tmp_path / "project"
    cache = project / ".cache" / "kernel-sandbox"
    cache.mkdir(parents=True)
    with pytest.raises(SandboxUnavailable, match="holds the cache folder of the sandboxed kernels"):
        manager(cache_dir=str(cache)).start_kernel(kernel_name=NAME, cwd=str(project))


def test_refuses_a_notebooks_folder_inside_jupyters_runtime_folder(tmp_path, monkeypatch):
    # The private folders of the other sandboxed kernels, with their keys, are in the runtime folder.
    runtime = tmp_path / "runtime"
    project = runtime / "kernel-sandbox" / "notebooks"
    project.mkdir(parents=True)
    monkeypatch.setenv("JUPYTER_RUNTIME_DIR", str(runtime))
    with pytest.raises(SandboxUnavailable, match="is inside"):
        manager(cache_dir=str(tmp_path / "cache")).start_kernel(kernel_name=NAME, cwd=str(project))
    assert [path.name for path in (runtime / "kernel-sandbox").iterdir()] == ["notebooks"]


@posix
def test_refuses_the_real_folder_above_a_home_folder_that_is_a_link(folders, tmp_path, monkeypatch):
    # As on many clusters, where /home/me leads to /gpfs/home/me.
    homes = tmp_path / "gpfs" / "home"
    (homes / "me").mkdir(parents=True)
    (tmp_path / "me").symlink_to(homes / "me")
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    with pytest.raises(SandboxUnavailable, match="which holds the home folder or files of other programs"):
        prepared(folders, tmp_path, homes)


@linux
@pytest.mark.parametrize("cache", ["~", "~/.cache"], ids=["the home folder", "the user's cache folder"])
def test_refuses_a_cache_folder_where_other_programs_keep_files(folders, tmp_path, monkeypatch, cache):
    # Every sandboxed kernel reads and writes the cache folder, as it does its notebook's folder.
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    (tmp_path / "home" / ".cache").mkdir(parents=True)
    notebook = tmp_path / "project"
    notebook.mkdir()
    with pytest.raises(SandboxUnavailable, match=r"c\.SandboxProvisioner\.cache_dir"):
        prepared(folders, tmp_path, notebook, cache_dir=cache)


@linux
def test_the_kernels_of_another_folder_get_another_cache_folder(folders, tmp_path):
    # A kernel must not change what the kernel of another notebook's folder loads from its cache.
    caches = []
    for name in ("first", "second"):
        notebook = tmp_path / name
        notebook.mkdir()
        cmd = prepared(folders, tmp_path, notebook)
        caches.append([place for _, _, place in binds_in(cmd, folders.cache)])
    assert caches[0] != caches[1]


@linux
def test_the_read_only_setting_does_not_show_the_home_folder_or_tmp(folders, tmp_path):
    notebook = tmp_path / "project"
    notebook.mkdir()
    cmd = prepared(folders, tmp_path, notebook, read_only=["~", "/tmp"])
    mounted = [place for _, _, place in binds_in(cmd, Path("/"))]
    assert str(Path.home()) not in mounted
    assert "/tmp" not in mounted


def checked_policy(tmp_path: Path) -> tuple[Policy, Path, Path]:
    """The rules of a kernel in project/sub with a .git, as the provisioner makes them after its checks, and the folder outside."""
    real = tmp_path / "project" / "sub"
    (real / ".git").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    repository = repository_of(real)
    policy = Policy(
        workdir=real,
        read_write=[real, tmp_path / "cache", tmp_path / "private"],
        read_only=[*repository],
        private=tmp_path / "private",
        home=tmp_path / "home",
        env={},
        executable="/usr/bin/python3",
        checked=(real, *repository),
    )
    return policy, real, outside


@posix
def test_the_profile_names_the_notebooks_folder_that_was_checked_after_a_link_takes_its_place(tmp_path):
    policy, real, outside = checked_policy(tmp_path)
    os.rename(real, tmp_path / "moved")
    real.symlink_to(outside)
    _, parameters = seatbelt.profile(policy)
    assert str(real) in parameters.values()
    assert str(outside) not in parameters.values()


@posix
def test_the_profile_names_the_git_folder_that_was_checked_after_a_link_takes_its_place(tmp_path):
    policy, real, _ = checked_policy(tmp_path)
    os.rename(real / ".git", real / "git-moved")
    (real / ".git").symlink_to("..")
    text, parameters = seatbelt.profile(policy)
    read_only = {name: path for name, path in parameters.items() if name.startswith("READ")}
    # The rule that denies writes names .git itself, and the folder above, where the link leads, is not readable as a whole.
    assert list(read_only.values()) == [str(real / ".git")]
    assert all(f'(subpath (param "{name}"))' in text for name in read_only)
