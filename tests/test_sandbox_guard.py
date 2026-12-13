"""The guard at the start of a sandboxed kernelspec's argv (kernel_sandbox/guard.py).

The provisioner removes the guard, and a client that ignores kernel
provisioners runs it and gets no kernel. The tests of the provisioner use a
script in place of bubblewrap, as in test_sandbox_folder.py, and start no kernel.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys

from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager
from traitlets.config import Config

from kernel_sandbox import bwrap, kernelspec
from kernel_sandbox.provisioner import INSIDE_CONNECTION_FILE

from .test_sandbox import KERNELS, NAME, REPO, executable, folders, linux, provisioner
from .test_sandbox_folder import prepared


def test_a_program_that_runs_the_argv_of_a_sandboxed_copy_does_not_start_the_kernel(tmp_path):
    marker = tmp_path / "kernel-ran.txt"
    kernel = tmp_path / "kernel.py"
    kernel.write_text(f"open({str(marker)!r}, 'w').write('without the sandbox')\n")
    original = {"argv": [sys.executable, str(kernel), "-f", "{connection_file}"], "display_name": "Python 3", "language": "python"}
    copy = kernelspec.sandboxed_spec(original)
    # As VS Code's Jupyter extension starts a kernel. From the repository, so that python -m imports the kernel_sandbox under test.
    run = subprocess.run(copy["argv"], cwd=REPO, capture_output=True, text=True)
    assert run.returncode != 0
    assert not marker.exists()
    assert "does not use kernel provisioners" in run.stderr


@linux
def test_the_provisioner_starts_the_original_command_of_a_sandboxed_copy(folders, tmp_path):
    spec_dir = tmp_path / "kernels" / "python3-copy"
    spec_dir.mkdir(parents=True)
    # The argv that python -m kernel_sandbox python3 writes.
    argv = [sys.executable, "-m", "kernel_sandbox.guard", "--", "python", "-m", "ipykernel_launcher", "-f", "{connection_file}"]
    (spec_dir / "kernel.json").write_text(
        json.dumps(
            {
                "argv": argv,
                "display_name": "Python 3 (ipykernel, sandboxed)",
                "language": "python",
                "metadata": {"kernel_provisioner": {"provisioner_name": "kernel-sandbox"}},
            }
        )
    )
    cmd = prepared(folders, tmp_path, folders.notebook, kernels=tmp_path / "kernels", name="python3-copy")
    # jupyter_client puts the server's own interpreter in place of "python".
    inside = str(bwrap.PRIVATE_INSIDE / INSIDE_CONNECTION_FILE)
    assert cmd[cmd.index("--") + 1 :] == [sys.executable, "-m", "ipykernel_launcher", "-f", inside]


@linux
def test_a_kernelspec_without_the_guard_logs_one_warning(folders, tmp_path, caplog):
    fake = executable(tmp_path / "bwrap", "#!/bin/sh\nexit 0\n")
    settings = Config({"SandboxProvisioner": {"bwrap_path": str(fake), "cache_dir": str(folders.cache)}})
    log = logging.getLogger("kernel_sandbox.tests.guard")
    specs = KernelSpecManager(kernel_dirs=[str(KERNELS)])
    manager = KernelManager(kernel_name=NAME, kernel_spec_manager=specs, config=settings, log=log)
    try:
        with caplog.at_level(logging.WARNING, logger=log.name):
            # A start and a restart, by the same provisioner.
            for _ in range(2):
                manager.pre_start_kernel(cwd=str(folders.notebook), env=dict(os.environ))
    finally:
        manager.cleanup_resources()
    assert len([record for record in caplog.records if "kernel_sandbox.guard" in record.getMessage()]) == 1
