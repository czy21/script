#!/usr/bin/env python3

import logging

import json
import pathlib

import server
from util import (
    collection as collection_util,
    path as path_util,
    file as file_util,
    template as template_util
)

logger = logging.getLogger()


class DockerRole(server.AbstractRole):

    def __init__(self, context: server.RoleContext) -> None:
        super().__init__(context)

        role_conf_dir = pathlib.Path(self.context.role_env["param_role_path"]) / "conf"

        self.container_compose = "podman compose" if self.context.role_env.get("param_container_engine") == 'podman' else f"{self.gen_sudo()} docker compose"

        self.root_compose_file = context.root_path.joinpath("compose.yml")

        self.role_deploy_env_file = context.role_out_path.joinpath(".env")
        self.role_compose_file = context.role_out_path.joinpath("compose.yml")
        self.role_deploy_swarm_file = context.role_out_path.joinpath("compose-swarm.yml")

        self.role_conf_path = context.role_out_path.joinpath("conf")
        
        self.role_init_sh = context.role_out_path.joinpath("init.sh")

        self.role_node_conf_path = self.context.role_node_path.joinpath("conf")
        self.role_node_deploy_file = self.context.role_node_path.joinpath("compose.yml")

        self.role_project_name = self.context.role_env.get("param_role_project_name", self.context.role_name)
        self.role_target_path = pathlib.Path(self.context.role_env.get("param_role_target_path", self.context.role_env.get("param_docker_data") + "/" + self.context.role_name))
        if self.role_target_path.parents.__len__() <= 1:
            raise Exception('role_target_path: {} parents length <= 1'.format(self.role_target_path))
        self.role_target_conf_path = self.role_target_path.joinpath("conf")
        self.role_target_back_path = self.role_target_path.joinpath('back')

        self.context.role_env['param_role_conf_files'] = [t.relative_to(role_conf_dir) for t in role_conf_dir.iterdir()] if role_conf_dir.exists() else []

    def gen_sudo(self):
        self.container_sudo = self.context.role_env.get("param_container_sudo", True)
        return "sudo" if self.container_sudo else ""

    def compose_cmd(self, project_name, option):
        role_compose_files = []
        if self.context.role_env.get('param_include_root_compose', True):
            role_compose_files.append(self.root_compose_file.as_posix())
        role_compose_files.append(self.role_compose_file.as_posix())
        if self.role_node_deploy_file.exists():
            role_compose_files.append(self.role_node_deploy_file)
        cmd = [
            self.container_compose
        ]
        env_file = self.context.role_out_path.joinpath('.env')
        if self.container_compose == 'podman compose' and env_file.exists():
            cmd.append(f'--env-file {env_file.as_posix()}')

        cmd.append(f'--progress plain --project-name {project_name}')
        cmd.append(" ".join(["--file {0}".format(t) for t in role_compose_files]))
        cmd.append(option)

        cmd = collection_util.flat_to_str(cmd)
        return f"""(
    cd {self.context.role_out_path.as_posix()}
    {cmd}
)"""

    def install(self) -> list[str]:
        _cmds = []
        if self.role_conf_path.exists() or self.role_node_conf_path.exists():
            if self.context.args.rm_conf and self.role_target_conf_path.exists():
                _cmds.append("{0} rm -rfv {1}".format(self.gen_sudo(), self.role_target_conf_path.as_posix()))
            _cmds.append('{0} mkdir -p {2} && {0} cp -rv {1} {2}'.format(self.gen_sudo(), self.role_conf_path.as_posix(), self.role_target_path.as_posix()))
        if self.role_init_sh.exists():
            _cmds.append("bash {}".format(self.role_init_sh.as_posix()))
        if self.role_compose_file.exists():
            if self.context.args.debug:
                _cmds.append(self.compose_cmd(self.role_project_name, "config"))
            if self.context.role_env.get("param_swarm", False):
                _cmds.append(self.compose_cmd('swarm', f"config | sed '/^name: swarm/d' > {self.role_deploy_swarm_file.as_posix()}"))
                _cmds.append(f"docker stack deploy -c {self.role_deploy_swarm_file.as_posix()} {self.role_project_name}")
            else:
                up_args = ["up --detach --build --remove-orphans"]
                if self.context.args.recreate:
                    up_args.append("--force-recreate")
                _cmds.append(self.compose_cmd(self.role_project_name, collection_util.flat_to_str(up_args)))
        return _cmds

    def build(self) -> list[str]:
        docker_builder = self.context.role_env.get('param_docker_builder')
        _cmds = []
        registry_source_url = self.context.role_env.get('param_registry')
        registry_source_dir = self.context.role_env.get('param_registry_dir')

        role_versions = self.context.role_env.get('param_role_versions')

        if role_versions:
            for role_version in role_versions:
                role_version['platform'] = role_version.get('platform') or self.context.role_env.get('param_role_platform')
                role_version['Dockerfile'] = self.context.role_out_path / 'Dockerfile'
                role_version['build_args'] = f"--build-arg BASE_IMAGE={role_version.get('from')}"
        else:
            role_versions = [
                {
                    'platform': self.context.role_env.get('param_role_platform'),
                    'Dockerfile': t,
                    'name': "-".join(filter(lambda d: d != "", [self.context.role_name, t.name.replace("Dockerfile", "").lower()])),
                    'tags': [self.context.role_env.get("param_role_version", "latest")],
                }
                for t in sorted(self.context.role_out_path.glob("Dockerfile*"), reverse=True)
            ]
        if self.context.args.target.startswith("Dockerfile"):
            registry_targets = self.context.args.param.get("param_registry_targets", "").split(",")
            registry_targets = [r.strip() for r in registry_targets if r.strip()]
            registry_target_names = [r for r in registry_targets if r != "registry"]

            for version in role_versions:
                image_name = version.get("name", self.context.role_name)
                image_tags = version.get("tags")
                dockerfile = version.get("Dockerfile").as_posix()
                build_args = version.get("build_args", "")

                registry_source_tag = self.get_image_tag(registry_source_url, registry_source_dir, image_name, image_tags[0])
                registry_source_tags = [self.get_image_tag(registry_source_url, registry_source_dir, image_name, t) for t in image_tags[1:]]
                registry_target_tags = []

                for target in registry_target_names:
                    target_url = self.context.role_env.get(f"param_registry_target_{target}")
                    target_username = self.context.role_env.get(f"param_registry_target_{target}_username")
                    registry_target_tags.append(self.get_image_tag(target_url, target_username, image_name, image_tags[0]))
                    registry_target_tags.extend([self.get_image_tag(target_url, target_username, image_name, t) for t in image_tags[1:]])

                docker_build = 'docker build'
                if docker_builder:
                    docker_build = f'docker buildx build --builder {docker_builder} --load'
                    image_platform = version.get('platform')
                    if image_platform:
                        docker_build = f'{docker_build} --platform {image_platform}'

                _cmds.append(
                    f"{docker_build} --progress=plain {build_args} "
                    f"--label org.opencontainers.image.source={self.context.role_env.get('param_registry_git_repo')}/tree/main/{self.context.role_name} "
                    f"--label org.opencontainers.image.licenses=MIT "
                    f"--tag {registry_source_tag} "
                    f"--file {dockerfile} {self.context.role_out_path.as_posix()} --pull "
                )

                _cmds.extend(
                    f"docker tag {registry_source_tag} {tag}"
                    for tag in [*registry_source_tags, *registry_target_tags]
                )

                if self.context.args.push:
                    if "registry" in registry_targets:
                        _cmds.extend(f"docker push {tag}" for tag in [registry_source_tag, *registry_source_tags])
                    _cmds.extend(f"docker push {tag}" for tag in registry_target_tags)
        repositories = []
        if self.context.args.target == "doc" or self.context.args.check:
            _check_cmds = []
            images = self.context.role_build_path / 'images'
            if self.role_compose_file.exists():
                self.container_compose = 'docker compose'
                _check_cmds.append(self.compose_cmd(self.role_project_name, f"config --images | sort -u >> {images.as_posix()}"))
            for t in role_versions:
                if t['Dockerfile'].exists():
                    _check_cmds.append(f"docker build --progress=plain --call=outline {t.get('build_args', '')} {self.context.role_out_path.as_posix()} 2>&1 | sed -n 's/.*load metadata for //p' >> {images.as_posix()}")
            server.execute(collection_util.flat_to_str(_check_cmds, delimiter=" && "))
            repositories.extend(super().get_check_images(images))
            if self.context.args.check: file_util.write_text(self.context.role_build_path / 'repositories.json', json.dumps(repositories, indent=2))
        if self.context.args.target == "doc":
            registry_git_repo_raw_format = self.context.role_env.get("param_registry_git_repo_raw", '') + "/main/{0}/docker/{1}"
            md_param = {
                "param_role_name": self.context.role_name,
                "param_registry_git_repo": "{}/{}/{}".format(self.context.role_env.get("param_registry_git_repo"), "tree/main", self.context.role_name),
                "param_repositories": repositories,
                "param_role_build": [
                    {
                        "name": t.name,
                        "command": "",
                        "rawUrl": registry_git_repo_raw_format.format(self.context.role_name, t.name)
                    } for t in sorted(self.context.role_out_path.glob("Dockerfile*"), reverse=True)
                ],
                "param_role_install": {
                    "name": self.role_compose_file.name,
                    "command": self.container_compose + " --project-name {0} --file compose.yml up --detach --remove-orphans".format(self.role_project_name),
                    "rawUrl": registry_git_repo_raw_format.format(self.context.role_name, self.role_compose_file.name)
                } if self.role_compose_file.exists() else None
            }

            if md_param.get("param_docker_dockerfiles"):
                if self.context.role_env.get('param_role_versions'):
                    md_param.get("param_docker_dockerfiles")[0]['command'] = "\n".join([
                        "docker build {0} --tag {1} --file {2} . --pull".format(t.get('build_args', ''), self.get_image_tag(registry_source_url, registry_source_dir, t.get('name')), 'Dockerfile')
                        for t in role_versions
                    ])
                else:
                    file_util.write_text(self.context.role_out_path.joinpath("version"), self.context.role_env.get("param_role_version", "latest"))
            self.role_doc_content = template_util.Template(file_util.read_text(self.root_doc_template_file)).render(**md_param)
        return _cmds

    def get_image_tag(self, registry_url, registry_dir, image_name, image_tag=None):
        image_name = path_util.join_path(registry_url, registry_dir, image_name)
        image_tag = self.context.args.tag or image_tag or self.context.role_env.get("param_role_version", "latest")
        return f"{image_name}:{image_tag}"

    def delete(self) -> list[str]:
        _cmds = []
        if self.role_compose_file.exists():
            _cmds.append(self.compose_cmd(self.role_project_name, "down --remove-orphans"))
        return _cmds

    def backup(self) -> list[str]:
        _cmds = [
            f"sudo mkdir -p {self.role_target_back_path.as_posix()}"
        ]
        for t in self.context.role_env.get("param_role_backups", []):
            t_type = t.get('type')
            rsync_option = t.get('rsync_option') or ''
            rsync_option += " --exclude='*.log'" if '--include' not in rsync_option else ''
            if t_type == 'bind':
                _cmds.append(f"""(
    sudo rsync -av {rsync_option} {t.get('source')} {self.role_target_back_path.as_posix()}/
)""")
            if t_type == 'volume':
                _cmds.append(f"""(
    mp=$(docker volume inspect {t.get('source')} --format '{{{{.Mountpoint}}}}')
    if [ -n "$mp" ];then
        mpp=$(realpath $mp/../)
        echo $mpp 
        sudo rsync -av {rsync_option} $mpp {self.role_target_back_path.as_posix()}/
    fi
)""")
        _cmds.append(f"""
    sudo tar zcf {self.role_target_back_path.parent / 'back.tar.gz'} -C {self.role_target_back_path.as_posix()} .
    sudo rm -rf {self.role_target_back_path.as_posix()}
""")
        return _cmds

    def restore(self) -> list[str]:
        return []

    def get_merge_ignore_pattern(self):
        return ["compose.yml"]


if __name__ == '__main__':
    server.Installer(pathlib.Path(__file__).parent, role_impl=DockerRole, role_deep=2).run()
