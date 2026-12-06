#!/usr/bin/env python3
import logging
import sys

import argparse
import pathlib

import server
from util import (
    collection as collection_util,
    file as file_util,
    yaml as yaml_util,
)

logger = logging.getLogger()

if __name__ == '__main__':
    root_path = pathlib.Path(__file__).parent
    installer = server.Installer(root_path=root_path, arg_parser=argparse.ArgumentParser(formatter_class=server.ArgParseHelpFormatter, conflict_handler="resolve"))
    private_key = installer.tmp_path.joinpath("private-key").as_posix()

    installer.arg_parser.add_argument('--host', type=str, help="playbook host")
    installer.arg_parser.add_argument('--file', required=True,  type=str, help="playbook file")
    installer.arg_parser.add_argument('--list-tags', action="store_true", help="list all available tags")
    installer.arg_parser.add_argument('--list-tasks', action="store_true", help="list all available tasks")

    installer.arg_parser.add_argument('-l', '--limit', required=False, type=str, help="further limit selected hosts to an additional pattern")
    installer.arg_parser.add_argument('-t', '--tags', required=False, type=str, help="only run plays and tasks tagged with these values. This argument may be specified multiple times.")
    installer.arg_parser.add_argument('-k', '--ask-pass', action="store_true", help="ask for connection password")
    installer.arg_parser.add_argument('-u', '--user', required=False, type=str, help="connect as this user (default=[param_user])")
    installer.arg_parser.add_argument('--step', action="store_true", help="one-step-at-a-time: confirm each task before running")
    args = installer.arg_parser.parse_args()
    args.param = dict(args.param)

    if args.debug:
        logger.setLevel(logging.DEBUG)

    play_host = args.host

    if not play_host:
        play_host = root_path / "host"
    elif "," not in play_host:
        play_host = pathlib.Path(play_host)

        if not play_host.is_absolute():
            play_host = root_path / f"host-{args.host}"

        if not play_host.exists():
            logger.error(f"{play_host} not found")
            sys.exit(0)

    play_host = pathlib.Path(play_host).as_posix() if isinstance(play_host, pathlib.Path) else play_host

    play_file = pathlib.Path(args.file).as_posix() if pathlib.Path(args.file).is_absolute() else root_path.joinpath(args.file).as_posix()
    if not pathlib.Path(private_key).exists():
        logger.error("ssh private-key not found")
        sys.exit(0)

    env_dict = installer.load_env_file(args.env_active, args.param)
    env_dict['param_debug'] = args.debug
    env_dict['param_source_home'] = pathlib.Path().home().as_posix()
    file_util.write_text(root_path.joinpath("vars/env.yml"), yaml_util.dump(env_dict))
    if not args.user:
        args.user = env_dict["param_user"]
    _cmds = ["chmod 600 {0}".format(private_key)]
    ansible_playbook_cmd = [
        "LC_ALL=C.UTF-8",
        "ANSIBLE_DEPRECATION_WARNINGS=0",
        "ANSIBLE_SUDO_PASS=0",
        "ANSIBLE_HOST_KEY_CHECKING=0",
        "ANSIBLE_FORCE_COLOR=1",
        "ANSIBLE_CALLBACK_RESULT_FORMAT=yaml",
        "ANSIBLE_CHECK_MODE_MARKERS=yes",
        "ANSIBLE_LOG_PATH=" + root_path.joinpath("build.log").as_posix(),
        "$HOME/.python3/bin/ansible-playbook",
        "--ssh-common-args \'-o StrictHostKeyChecking=no\'",
        "--ssh-extra-args \'-o StrictHostKeyChecking=no\'",
        "--scp-extra-args \'-o StrictHostKeyChecking=no\'",
        "--inventory", play_host, play_file,
        "--flush-cache",
        "--ask-pass" if args.ask_pass else ["--private-key", private_key]
    ]

    if args.list_tags:
        ansible_playbook_cmd.append("--list-tags")
    if args.list_tasks:
        ansible_playbook_cmd.append("--list-tasks")
    if args.limit:
        ansible_playbook_cmd.append(f"--limit {args.limit}")
    if args.tags:
        ansible_playbook_cmd.append(f"--tags {args.tags}")
    if args.user:
        ansible_playbook_cmd.append(f"--user {args.user}")
    if args.param:
        ansible_playbook_cmd.append(f"--extra-vars \"{args.param}\"")

    if args.step:
        ansible_playbook_cmd.append("--step")
    ansible_playbook_cmd.append("-v")
    if args.dry_run:
        ansible_playbook_cmd.append("--check")
    _cmds.append(collection_util.flat_to_str(ansible_playbook_cmd))
    server.execute(collection_util.flat_to_str(_cmds, delimiter=" && "), is_return=False, dry_run=False)
