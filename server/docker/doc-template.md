# {{ param_role_name }}
- {{ param_registry_git_repo }}
{% if param_repositories %}
| Name | Latest |
| ---- | ------ |
{%- for t in param_repositories %}
| [{{ t["name"] }}:{{ t["version"] }}]({{ t['repository'] }}) | {{ t['latest'] }} |
{%- endfor %}
{%- endif %}
{%- if param_role_build %}
## Build
{%- for t in param_role_build %}
- [{{ t["name"] }}]({{ t['rawUrl'] }})
{% if t["command"] %}
```bash
{{ t["command"] }}
```
{% endif %}
{%- endfor %}
{%- endif %}
{%- if param_role_install %}
## Install
- [{{ param_role_install['name'] }}]({{ param_role_install['rawUrl'] }})
{% if param_role_install["command"] %}
```bash
{{ param_role_install['command'] }}
```
{% endif %}
{%- endif %}