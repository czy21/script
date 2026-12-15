#!/usr/bin/env python3
import inspect
import logging
import os
import pathlib
import subprocess
import re
import getpass

if os.name != "nt":
    import pwd

logger = logging.getLogger()

def get_user():
    return getpass.getuser()

def get_uid(name, default=1000):
    if os.name == "nt":
        return name
    try:
        return pwd.getpwnam(name).pw_uid
    except KeyError as e:
        logger.debug(e)
    return default


def get_gid(name, default=1000):
    if os.name == "nt":
        return name
    try:
        return pwd.getpwnam(name).pw_gid
    except KeyError as e:
        logger.debug(e)
    return default


def action_formatter(action_name: str, message=None):
    return "{0} => {1}".format(action_name, message)


def print_default(msg_lines, proc: subprocess.Popen, func_param) -> None:
    for line in msg_lines:
        line = line.strip()
        if line:
            logger.info(line)

def get_version_number(s):
    m = re.match(r'v?\d+(?:\.\d+)+', s)
    return tuple(map(int, m.group().lstrip('v').split('.'))) if m else None

def execute(
        cmd,
        func=print_default,
        func_param=None,
        encoding="utf-8",
        is_input=True,
        is_return=True,
        print_method=None,
        shell=os.name == 'nt',
        dry_run=False
):
    if os.name == 'nt':
      cmd = cmd.replace('sudo ', '')
    if not cmd: return
    logger.debug('\n'+cmd)
    if is_input:
        input_exec = str(input("Are you sure you want to execute (y/n)?").strip())
        if input_exec != "y":
            return
    if not dry_run:
        if is_return:
            with subprocess.Popen(
                ["sh", "-c", "PATH=$PATH:/usr/local/bin;{0}".format(cmd)], 
                stdout=subprocess.PIPE, 
                encoding=encoding, 
                shell=shell
            ) as proc:
                func(iter(proc.stdout.readline, ''), proc, func_param)
                ret = proc.stdout.read()
                proc.stdout.close()
                proc.wait()
                return ret
        else:
            if print_method is None:
                subprocess.Popen(["sh", "-c", "PATH=$PATH:/usr/local/bin;{0}".format(cmd)], shell=shell).wait()
            else:
                with subprocess.Popen(
                    ["sh", "-c", "PATH=$PATH:/usr/local/bin;{0}".format(cmd)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    encoding=encoding,
                    shell=shell,
                    bufsize=1,
                ) as proc:
                    for line in proc.stdout:
                        if print_method == 'print':
                            print(line, end="", flush=True)
                        if print_method == 'logger':
                            logger.info(line.rstrip())
                    proc.wait()