# Changelog

## Unreleased

### Changed

- The server's log now names the folders outside its environment that a sandboxed Python kernel can read, such as the project folder of a package installed in editable mode.
- Each notebook's folder now has a cache folder of its own, inside `c.SandboxProvisioner.cache_dir`, so a sandboxed kernel can no longer change what the kernel of another folder loads from the cache.
  Caches of earlier versions stay in `cache_dir` and are no longer used.

### Fixed

- A sandboxed kernelspec no longer starts a kernel without the sandbox in clients that ignore kernel provisioners, such as VS Code.
  The kernel now fails to start there, with an error that says why.
  Make your existing sandboxed kernelspecs again with `python -m kernel_sandbox <kernel name>` to get this protection.
- The kernel can no longer change the Jupyter server's environment when it is inside the notebook's folder, such as a `.venv` that holds JupyterLab.
  The server now logs a warning when the notebook's folder itself is on its import path, because a file that the kernel saves there under the name of a module would run in the server.
  This is the case when `python -m jupyterlab` started the server there, as JupyterLab Desktop does in its working directory, or when `PYTHONPATH` lists the folder.
- The kernel refuses to start when `c.SandboxProvisioner.cache_dir` is the home folder, the user's cache folder (such as `~/.cache`) or another folder that other programs use.
  Every sandboxed kernel can write to the cache folder, so it has to be a folder of its own.
- The kernel now starts under bubblewrap when the home folder is a symbolic link, as on many HPC clusters.
  The parent folders of the link's target are refused as a notebook's folder, as the parent folders of the home folder already were.
- The values of a kernelspec's `env` are no longer on bubblewrap's command line, where every user of the machine could read them.

## 0.2.0

### New

- The sandboxed kernel runs on Windows 11, in a process security environment of Windows, without WSL2. It needs Windows 11 24H2 or 25H2 with the update of September 2026 or a later one. On Windows the kernel can reach servers on the computer's loopback (127.0.0.1), such as a local model server.

### Changed

- When bubblewrap cannot start the kernel, the error message names the setting that runs the kernel under Landlock instead, on a Linux kernel whose Landlock can refuse TCP.
- In a container that refuses the mounts of bubblewrap, such as on mybinder.org, the error message reports the refused mounts in place of advice on user namespaces.
- The code moved from Whybook's repository to its own.

## 0.1.0

The first release, from Whybook's repository.

- The kernel provisioner `kernel-sandbox` runs any kernel under bubblewrap or Landlock on Linux, and under Seatbelt on macOS.
- `python -m kernel_sandbox <kernel name>` makes a sandboxed copy of an installed kernel.
