#!/usr/bin/python3
# -*- coding: utf-8 -*-
#
# vim: set ts=4
#
# Copyright 2024-present Linaro Limited
#
# SPDX-License-Identifier: MIT

import re
import shlex
import tempfile

from pathlib import Path
from typing import Dict, List, Any, Optional
from tuxlava.argparse import filter_options
from tuxlava.exceptions import InvalidArgument, MissingArgument, TuxLavaError
from tuxlava.devices import Device
from tuxlava.tests import Test
from tuxlava.tests.yamltest import YamlTest
from tuxlava.tuxmake import TuxBuildBuild, TuxMakeBuild
from tuxlava.utils import pathurlnone, secret_headers

TEST_DEFINITIONS = "https://github.com/Linaro/test-definitions/releases/download/2026.09.02/2026.09.tar.zst"

# Artefacts that can carry a secret header
SECRET_ARTEFACTS = {
    "ap_romfw",
    "bios",
    "bl1",
    "boot",
    "dtb",
    "fip",
    "kernel",
    "mcp_fw",
    "mcp_romfw",
    "modules",
    "pflash",
    "ramdisk",
    "rootfs",
    "scp_fw",
    "scp_romfw",
    "uefi",
}

# Supported device-dict config variables
# Update this list when adding new variables to device-dict configs
DEVICE_DICT_VARS = {
    "action_timeout_bootloader_interrupt",
    "action_timeout_power_off",
    "boot_character_delay",
    "boot_method",
    "booti_dtb_addr",
    "booti_kernel_addr",
    "booti_ramdisk_addr",
    "bootloader_prompt",
    "bootz_dtb_addr",
    "bootz_kernel_addr",
    "bootz_ramdisk_addr",
    "connection_command",
    "console_device",
    "docker_cpus",
    "docker_memory",
    "docker_shell_extra_arguments",
    "efi_grub",
    "efinet",
    "environment",
    "extra_kernel_args",
    "fastboot_auto_detection",
    "fastboot_options",
    "fastboot_sequence",
    "fastboot_serial_number",
    "flash_cmds_order",
    "flasher_deploy_commands",
    "grub_needs_interrupt",
    "hard_reset_command",
    "interrupt_char",
    "interrupt_prompt",
    "mac_addr",
    "memory",
    "net_interface",
    "netdevice",
    "power_off_command",
    "power_on_command",
    "pre_os_command",
    "pre_power_command",
    "pxe_net_configured",
    "test_character_delay",
    "uboot_needs_interrupt",
    "usbg_ms_commands",
    "user_commands",
}


def tuxbuild_url(s):
    try:
        return TuxBuildBuild(s.rstrip("/"))
    except TuxBuildBuild.Invalid as e:
        raise InvalidArgument(str(e))


def tuxmake_directory(s):
    try:
        return TuxMakeBuild(s)
    except TuxMakeBuild.Invalid as e:
        raise InvalidArgument(str(e))


class Job:
    def __init__(
        self,
        *,
        device: str,
        bios: str = None,
        bl1: str = None,
        commands: List[str] = [],
        qemu_image: str = None,
        qemu_binary: str = None,
        qemu_args: List[str] = [],
        dtb: str = None,
        kernel: str = None,
        boot: str = None,
        ap_romfw: str = None,
        mcp_fw: str = None,
        mcp_romfw: str = None,
        fip: str = None,
        enable_kvm: bool = False,
        enable_trustzone: bool = False,
        enable_cca: bool = False,
        enable_network: bool = False,
        prompt: str = None,
        ramdisk: str = None,
        rootfs: str = None,
        rootfs_partition: int = None,
        shared: str = None,
        scp_fw: str = None,
        scp_romfw: str = None,
        shell: bool = False,
        ssh_host: str = None,
        ssh_prompt: str = None,
        ssh_port: int = 0,
        ssh_user: str = None,
        ssh_identity_file: str = None,
        tests: List[str] = [],
        test_definitions: str = None,
        test_yaml: List[str] = [],
        timeouts: Dict[str, int] = {},
        tux_prompt: str = None,
        uefi: str = None,
        boot_args: str = None,
        secrets: Dict[str, Any] = {},
        modules: str = None,
        overlays: List[str] = [],
        downloads: Dict[str, Any] = {},
        pflash: List[str] = [],
        parameters: Dict[str, str] = {},
        deploy_os: str = "debian",
        tuxbuild: str = None,
        tuxmake: str = None,
        job_definition: str = None,
        tmpdir: Path = None,
        cache_dir: Path = None,
        visibility: str = "public",
        device_dict: Path = None,
    ) -> None:
        self.device = device
        self.device_dict = device_dict
        self.bios = bios
        self.bl1 = bl1
        self.commands = list(commands or [])
        self.qemu_image = qemu_image
        self.qemu_binary = qemu_binary
        self.qemu_args = " ".join(qemu_args).strip()
        self.dtb = dtb
        self.kernel = kernel
        self.boot = boot
        self.ap_romfw = ap_romfw
        self.mcp_fw = mcp_fw
        self.mcp_romfw = mcp_romfw
        self.fip = fip
        self.enable_kvm = enable_kvm
        self.enable_trustzone = enable_trustzone
        self.enable_cca = enable_cca
        self.enable_network = enable_network
        self.prompt = prompt
        self.ramdisk = ramdisk
        self.rootfs = rootfs
        self.rootfs_partition = rootfs_partition
        self.shared = shared
        self.scp_fw = scp_fw
        self.scp_romfw = scp_romfw
        self.shell = shell
        self.ssh_host = ssh_host
        self.ssh_prompt = ssh_prompt
        self.ssh_port = ssh_port
        self.ssh_user = ssh_user
        self.ssh_identity_file = ssh_identity_file
        self.tests = list(tests or [])
        self.timeouts = dict(timeouts or {})
        self.tux_prompt = tux_prompt
        self.uefi = uefi
        self.boot_args = boot_args
        self.secrets = dict(secrets or {})
        self.modules = modules
        self.overlays = list(overlays or [])
        self.downloads = dict(downloads or {})
        self.pflash = list(pflash or [])
        self.parameters = dict(parameters or {})
        self.deploy_os = deploy_os
        self.tuxbuild = tuxbuild
        self.tuxmake = tuxmake
        self.job_definition = job_definition
        self.tmpdir = tmpdir
        self.cache_dir = cache_dir
        self.test_definitions = test_definitions
        self.test_yaml = list(test_yaml or [])
        self.extra_assets = []
        self.tux_boot_args = None
        self.visibility = visibility

    def __str__(self) -> str:
        tests = "_".join(str(t) for t in self.tests) if self.tests else "boot"
        return f"Job {self.device}/{tests}"

    @property
    def lava_job_tags(self):
        tags = self.parameters.get("TAGS") if self.parameters else ""
        return tags.split(",") if tags else ""

    @property
    def lava_job_priority(self):
        priority = (
            self.parameters.get("LAVA_JOB_PRIORITY", "low")
            if self.parameters
            else "low"
        )
        if not re.match("^(100|[1-9][0-9]?|low|medium|high)$", str(priority)):
            raise InvalidArgument(
                "argument --parameters LAVA_JOB_PRIORITY must be a value between 1-100 or one of 'low', 'medium' or 'high'"
            )
        return priority

    def initialize(self) -> str:
        # Initialize Job class
        overlays = []

        # Grab the modules path from parameters if available, else set it
        # as "/" by default
        if isinstance(self.modules, str):
            self.modules = [
                self.modules,
                self.parameters.get("MODULES_PATH", "/") if self.parameters else "/",
            ]

        if self.tuxbuild or self.tuxmake:
            tux = (
                tuxbuild_url(self.tuxbuild)
                if self.tuxbuild
                else tuxmake_directory(self.tuxmake)
            )
            self.kernel = self.kernel or tux.kernel
            self.modules = self.modules or tux.modules
            self.device = self.device or f"qemu-{tux.target_arch}"
            if self.device == "qemu-armv5":
                self.dtb = tux.url + "/dtbs/versatile-pb.dtb"
            if self.parameters:
                if self.modules:
                    module, path = self.modules
                    modules_path = self.parameters.get("MODULES_PATH", path)
                    self.modules = [module, modules_path]

                for k in self.parameters:
                    if isinstance(self.parameters[k], str):
                        self.parameters[k] = self.parameters[k].replace(
                            "$BUILD/", tux.url + "/"
                        )
        else:
            for k, v in self.parameters.items():
                if isinstance(v, str) and "$BUILD/" in v:
                    raise InvalidArgument(
                        "parameter with '$BUILD/' substitution requires --tuxbuild or --tuxmake"
                    )

        if self.shell:
            if "hacking-session" not in self.tests:
                self.tests.append("hacking-session")
            if not self.parameters.get("PUB_KEY"):
                keys = list(Path("~/.ssh/").expanduser().glob("id_*.pub"))
                if len(keys) == 0:
                    raise TuxLavaError("no ssh public key in ~/.ssh/")
                self.parameters["PUB_KEY"] = "\n\n".join(
                    k.read_text(encoding="utf-8").rstrip() for k in keys
                )

        if self.commands:
            self.tests.append("commands")
            self.commands = " ".join([shlex.quote(s) for s in self.commands])

        if "hacking-session" in self.tests:
            self.enable_network = True
            if not self.parameters.get("PUB_KEY"):
                raise MissingArgument("argument missing --parameters PUB_KEY='...'")

        self.device = Device.select(self.device)()
        self.tests = [Test.select(t)(self.timeouts.get(t)) for t in self.tests]
        self.tests += [YamlTest(url) for url in self.test_yaml]
        self.device.validate(**filter_options(self))
        # Which artefacts came from the command line. This must be before
        # device.default(), it fills in the rest. A secret without an
        # artefact is only used on these.
        self.given_artefacts = {
            name for name in SECRET_ARTEFACTS if getattr(self, name, None)
        }
        self.device.default(self)

        # Load device dict config if --device-dict provided
        self.d_dict_config: Optional[Dict[str, Any]] = None
        if self.device_dict:
            if not self.device_dict.exists():
                raise InvalidArgument(f"Device dict file not found: {self.device_dict}")
            # Load from external Jinja2 file (provided by kci-runner/baklaweb)
            from jinja2 import Environment, FileSystemLoader

            env = Environment(loader=FileSystemLoader(self.device_dict.parent))
            template = env.get_template(self.device_dict.name)
            module = template.module

            # Check for unknown variables in device-dict config
            defined_vars = {name for name in dir(module) if not name.startswith("_")}
            unknown_vars = defined_vars - DEVICE_DICT_VARS
            if unknown_vars:
                raise InvalidArgument(
                    f"Unknown variable(s) in device dict '{self.device_dict.name}': "
                    f"{', '.join(sorted(unknown_vars))}. "
                    f"Supported variables: {', '.join(sorted(DEVICE_DICT_VARS))}"
                )

            self.d_dict_config = {}
            for name in DEVICE_DICT_VARS:
                if hasattr(module, name):
                    self.d_dict_config[name] = getattr(module, name)

        if self.shared is not None and not self.device.name.startswith("qemu-"):
            raise InvalidArgument("--shared options is only available for qemu devices")

        if self.tests:
            tests = [t.name for t in self.tests]
            if sorted(list(set(tests))) != sorted(tests):
                raise InvalidArgument("each test should appear only once")

        # Allow rootfs_partition to be set via parameters
        # Note: LAVA uses partition number as an array index (0-based), not partition table number
        if self.parameters and not self.rootfs_partition:
            rootfs_partition_param = self.parameters.get("ROOTFS_PARTITION")
            if rootfs_partition_param is not None:
                try:
                    partition_num = int(rootfs_partition_param)
                    if partition_num < 1 or partition_num > 16:
                        raise InvalidArgument(
                            f"ROOTFS_PARTITION must be between 1 and 16, got: {partition_num}"
                        )
                    # Convert from partition table numbering (1-based) to LAVA index (0-based)
                    self.rootfs_partition = partition_num - 1
                except (ValueError, TypeError) as e:
                    raise InvalidArgument(
                        f"ROOTFS_PARTITION must be a valid integer, got: {rootfs_partition_param}"
                    ) from e

        if self.device.flag_cache_rootfs:
            self.rootfs = pathurlnone(self.rootfs)

        if self.modules and not self.device.name.startswith("fastboot-"):
            overlays.append(("modules", self.modules[0], self.modules[1]))
            self.extra_assets.append(self.modules[0])

        # When using --shared without any arguments, point to cache_dir
        if self.shared is not None:
            if not self.shared:
                assert self.cache_dir
                self.shared = [str(self.cache_dir), "/mnt/tuxrun"]
            self.extra_assets.append(("file://" + self.shared[0], False))

        for index, item in enumerate(self.overlays):
            overlays.append((f"overlay-{index:02}", item[0], item[1]))
            self.extra_assets.append(item[0])

        # get test definitions url, when required
        if any(t.need_test_definition for t in self.tests):
            self.test_definitions = pathurlnone(
                self.test_definitions or TEST_DEFINITIONS
            )

        for _, v in self.parameters.items():
            if isinstance(v, str) and v.startswith("file://"):
                self.extra_assets.append(v)

        # Create the temp directory
        if self.tmpdir is None:
            self.tmpdir = Path(tempfile.mkdtemp(prefix="tuxlava-"))

        self.tux_boot_args = (
            " ".join(shlex.split(self.boot_args)) if self.boot_args else None
        )

        self.overlays = overlays
        # Fail here. An unknown artefact renders no header, and the
        # download would fail much later, inside LAVA.
        known = SECRET_ARTEFACTS | {name for name, _, _ in self.overlays}
        unknown = (
            {key.split(":", 1)[0] for key in self.secrets if ":" in key} - known - {""}
        )
        if unknown:
            raise InvalidArgument(
                f"argument --secrets unknown artefact(s): {', '.join(sorted(unknown))}"
            )

        # Add extra assets from device
        self.extra_assets.extend(self.device.extra_assets(**vars(self)))

        if self.visibility not in ("public", "personal", "group"):
            raise InvalidArgument(
                "'visibility' must be 'public', 'personal', or 'group'"
            )

    def render(self):
        def_arguments = {
            "bios": self.bios,
            "bl1": self.bl1,
            "commands": self.commands,
            "device": self.device,
            "qemu_image": self.qemu_image,
            "qemu_binary": self.qemu_binary,
            "qemu_args": self.qemu_args,
            "dtb": self.dtb,
            "kernel": self.kernel,
            "boot": self.boot,
            "ap_romfw": self.ap_romfw,
            "mcp_fw": self.mcp_fw,
            "mcp_romfw": self.mcp_romfw,
            "fip": self.fip,
            "enable_kvm": self.enable_kvm,
            "enable_trustzone": self.enable_trustzone,
            "enable_cca": self.enable_cca,
            "enable_network": self.enable_network,
            "modules": self.modules,
            "overlays": self.overlays,
            "downloads": self.downloads,
            "pflash": self.pflash,
            "prompt": self.prompt,
            "ramdisk": self.ramdisk,
            "rootfs": self.rootfs,
            "rootfs_partition": self.rootfs_partition,
            "shared": self.shared,
            "scp_fw": self.scp_fw,
            "scp_romfw": self.scp_romfw,
            "ssh_host": self.ssh_host,
            "ssh_prompt": self.ssh_prompt,
            "ssh_port": self.ssh_port,
            "ssh_user": self.ssh_user,
            "ssh_identity_file": self.ssh_identity_file,
            "tests": self.tests,
            "test_definitions": self.test_definitions,
            "tests_timeout": sum(t.timeout for t in self.tests),
            "timeouts": self.timeouts,
            "tmpdir": self.tmpdir,
            "tux_boot_args": self.tux_boot_args,
            "tux_prompt": self.prompt,
            "parameters": self.parameters,
            "uefi": self.uefi,
            "boot_args": self.boot_args,
            "secrets": self.secrets,
            "secret_headers": secret_headers(
                self.secrets, self.given_artefacts | {n for n, _, _ in self.overlays}
            ),
            "deploy_os": self.deploy_os,
            "LAVA_JOB_PRIORITY": self.lava_job_priority,
            "tags": self.lava_job_tags,
            "visibility": self.visibility,
        }
        return self.device.definition(**def_arguments)
