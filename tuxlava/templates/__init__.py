# -*- coding: utf-8 -*-
#
# vim: set ts=4
#
# Copyright 2024-present Linaro Limited
#
# SPDX-License-Identifier: MIT

import json
from functools import lru_cache
from pathlib import Path

from tuxlava.utils import (
    compression,
    is_cpio_rootfs,
    kernel_type,
    secret_headers_yaml,
    yaml_quote,
)

BASE = (Path(__file__) / "..").resolve()

SHELL_PROMPTS = ["root@(.*):[/~]#", "[/~] #"]


def to_json(value):
    return json.dumps(value, ensure_ascii=False)


@lru_cache(maxsize=None)
def jobs():
    import jinja2

    env = jinja2.Environment(
        autoescape=False,
        trim_blocks=True,
        loader=jinja2.FileSystemLoader(str(BASE / "jobs")),
        undefined=jinja2.StrictUndefined,
    )
    env.globals["compression"] = compression
    env.globals["is_cpio_rootfs"] = is_cpio_rootfs
    env.globals["kernel_type"] = kernel_type
    env.filters["yaml_quote"] = yaml_quote
    env.filters["json"] = to_json
    env.globals["headers_yaml"] = secret_headers_yaml
    env.globals["shell_prompts"] = SHELL_PROMPTS
    return env


@lru_cache(maxsize=None)
def devices():
    import jinja2

    env = jinja2.Environment(
        autoescape=False,
        trim_blocks=True,
        loader=jinja2.FileSystemLoader(str(BASE / "devices")),
    )
    env.filters["json"] = to_json
    return env


@lru_cache(maxsize=None)
def tests():
    import jinja2

    return jinja2.Environment(
        autoescape=False,
        trim_blocks=True,
        loader=jinja2.FileSystemLoader(str(BASE / "tests")),
        undefined=jinja2.StrictUndefined,
    )
