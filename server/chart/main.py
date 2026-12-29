#!/usr/bin/env python3

import json
import logging
import re,os

import pathlib
import requests

import server
from util import (
    basic as basic_util,
    collection as collection_util,
    file as file_util,
    template as template_util,
    yaml as yaml_util,
)

logger = logging.getLogger()


class ChartRole(server.AbstractRole):

    def __init__(self, context: server.RoleContext) -> None:
        super().__init__(context)

        self.role_init_sh = context.role_out_path.joinpath("init.sh")

        self.role_apply_path = context.role_out_path / "apply"
        self.role_chart_file = self.context.role_path / "Chart.yaml"
        self.role_override_values_file = self.context.role_path / "values.override.yaml"

        self.role_node_values_file = self.context.role_node_path.joinpath("values.yaml")

    def install(self) -> list[str]:
        project_name = self.context.role_name
        project_variant = self.context.role_env.get("param_role_variant")
        if project_variant:
            project_name = f"{project_name}-{project_variant}"
        _cmds = []
        if self.role_init_sh.exists():
            _cmds.append("bash {}".format(self.role_init_sh.as_posix()))
        if self.role_apply_path.exists():
            _cmds.append(f"kubectl apply -f {self.role_apply_path.as_posix()}")
        if self.role_chart_file.exists():
            _cmds.append(f'helm dep up {self.context.role_out_path.as_posix()}')
            cmd = [
                f"helm upgrade --install {project_name} {self.context.role_out_path.as_posix()}"
            ]
            if self.role_override_values_file.exists():
                cmd.append(f"-f {self.role_override_values_file.as_posix()}")
            if self.role_node_values_file.exists():
                cmd.append(f"-f {self.role_node_values_file.as_posix()}")
            if not self.context.args.ignore_namespace:
                cmd.append("--namespace {0}".format(self.context.namespace))
            if self.context.args.create_namespace:
                cmd.append("--create-namespace")
            if self.context.args.dry_run:
                cmd.append("--dry-run")
            cmd.append("--reset-values --server-side=true")
            cmd = collection_util.flat_to_str(cmd)
            _cmds.append(cmd)
        return _cmds

    def build(self) -> list[str]:
        _cmds = []
        registry_source_url = self.context.role_env.get('param_registry')

        helm_registry_dir = self.context.role_env.get("param_helm_registry_dir")
        if self.context.args.target == "Chart":
            _cmds.append(f'helm dep up {self.context.role_out_path.as_posix()}')

            registry_targets = self.context.args.param.get("param_registry_targets", "").split(",")
            registry_targets = [r.strip() for r in registry_targets if r.strip()]

            registry_source_push = "registry" in registry_targets
            registry_target_names = [r for r in registry_targets if r != "registry"]

            cmds = [
                f"helm_dest=$(helm package {self.context.role_out_path} --destination {self.context.role_out_path} | sed 's/Successfully\\(.*\\)to: //g')",
                "echo $helm_dest"
            ]

            registry_target_ocis = []

            for target in registry_target_names:
                target_url = self.context.role_env.get(f"param_registry_target_{target}")
                target_username = self.context.role_env.get(f"param_registry_target_{target}_username")

                if not target_url:
                    logger.warning("registry target: %s not exist", target)
                    continue

                registry_target_ocis.append(f"{target_url}/{target_username}/{helm_registry_dir}")

            if registry_source_push:
                registry_target_ocis.append(f"{registry_source_url}/{helm_registry_dir}")

            if self.context.args.push:
                for t in registry_target_ocis:
                    cmds.append(f"helm push $helm_dest oci://{t} --registry-config ~/.docker/config.json")

            _cmds.append(";".join(cmds))
        repositories = []
        if self.context.args.target == "doc" or self.context.args.check:
            _check_cmds = []
            images = self.context.role_build_path / 'images'
            charts = self.context.role_build_path / 'charts'
            _check_cmds.append(f"helm dependency list {self.context.role_out_path} 2>/dev/null | sed '/^$/d;1d' | awk '{{if ($3 ~ /^oci:\\/\\//) print substr($3, 7) \"/\" $1 \":\" $2 >> \"{images.as_posix()}\"; else print $3 \" \" $1 \" \" $2 >> \"{charts.as_posix()}\"}}'")
            server.execute(collection_util.flat_to_str(_check_cmds, delimiter=" && "))
            repositories.extend(super().get_check_images(images))
            repositories.extend(self.get_check_charts(charts))
            if self.context.args.check: file_util.write_text(self.context.role_build_path / 'repositories.json', json.dumps(repositories, indent=2))
        if self.context.args.target == "doc":
            registry_git_repo_raw_format = self.context.role_env.get("param_registry_git_repo_raw", '') + "/main/{0}/chart/{1}"
            self.role_doc_content = template_util.Template(file_util.read_text(self.root_doc_template_file)).render(**{
                "param_role_name": self.context.role_name,
                "param_registry_git_repo": "{}/{}/{}".format(self.context.role_env.get("param_registry_git_repo"), "tree/main", self.context.role_name),
                "param_repositories": repositories,
                "param_role_install": {
                    "name": self.role_chart_file.name,
                    "command": f'helm dep up && helm upgrade --install {self.context.role_name}',
                    "rawUrl": registry_git_repo_raw_format.format(self.context.role_name, self.role_chart_file.name)
                } if self.role_chart_file.exists() else None
            })
        return _cmds

    def get_check_charts(self, charts_file):
        token_cache = {}
        charts = []
        if not charts_file.exists():
            return charts

        def get_repository_cache(key):
            if key in token_cache:
                return token_cache[key]
            response = requests.get(key)
            response.raise_for_status()
            response.encoding = "utf-8"
            token_cache[key] = yaml_util.load(response.text)
            return token_cache.get(key)

        for l in file_util.read_text(charts_file).splitlines():
            repository, name, version = l.split(' ')
            if not repository.startswith('https://'): continue
            version_major_match = re.match(r'v?(\d+)', version)
            version_major = int(version_major_match.group(1)) if version_major_match else None

            try:
                chart = {'name': name, 'version': version, 'repository': repository}
                if self.context.args.check:
                    repository_index = get_repository_cache(f"{repository.rstrip('/')}/index.yaml") or {}
                    chart_tags = sorted([x for x in repository_index.get('entries', {}).get(name, [])], key=lambda x: basic_util.get_version_number(x.get('version')), reverse=True)
                    chart_tags = [x.get('version') for x in chart_tags]
                    chart['latest'] = max((x for x in chart_tags if (v := basic_util.get_version_number(x)) and v[0] == version_major), key=basic_util.get_version_number, default=None) or version
                charts.append(chart)
            except Exception as e:
                logger.error(f"{self.context.role_path}: {e}")
        return charts

    def delete(self) -> list[str]:
        return ["helm delete {0} {1}".format(self.context.role_name, "" if self.context.args.ignore_namespace else "--namespace {0}".format(self.context.namespace))]

    def backup(self) -> list[str]:
        return []

    def restore(self) -> list[str]:
        return []

    def get_merge_ignore_pattern(self):
        return ["values.yaml"]


if __name__ == '__main__':
    server.Installer(pathlib.Path(__file__).parent, role_impl=ChartRole, role_deep=2).run()
