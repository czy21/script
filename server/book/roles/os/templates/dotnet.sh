#!/bin/bash
set -e

sudo install -m 0755 -d /usr/local/dotnet

for t in {{ param_sdk_dotnet_versions | replace(',', ' ') }};do
  curl -fsSL https://dot.net/v1/dotnet-install.sh | sudo bash -s -- {{ param_proxy and ('--azure-feed https://' ~ param_mirror_host ~ '/raw-proxy/builds.dotnet.microsoft.com/dotnet') or '' }} \
  --install-dir /usr/local/dotnet --version $t --verbose
done