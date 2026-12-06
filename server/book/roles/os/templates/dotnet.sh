#!/bin/bash
set -e

os_distribution="{{ param_ansible_distribution }}"
os_major_version="{{ param_ansible_distribution_major_version }}"

sudo install -m 0755 -d /usr/local/dotnet

for t in {{ param_sdk_dotnet_versions | replace(',', ' ') }};do
  curl -fsSL https://dot.net/v1/dotnet-install.sh | sudo bash -s -- {{ param_proxy and ('--azure-feed https://' ~ param_mirror_host ~ '/raw-proxy/builds.dotnet.microsoft.com/dotnet') or '' }} \
  --install-dir /usr/local/dotnet --version $t --verbose
done

if [ "debian" = "${os_distribution}" ]; then
    sudo apt-get -y update

    packages="ca-certificates libc6 libgcc-s1 libgssapi-krb5-2 libstdc++6 tzdata zlib1g"

    case "${os_major_version}" in
        12)
            packages="${packages} libicu72 libssl3"
            ;;
        13)
            packages="${packages} libicu76 libssl3t64"
            ;;
        *)
            ;;
    esac

    sudo apt-get -y install $packages
fi

if [ "ubuntu" = "${os_distribution}" ]; then
    sudo apt-get -y update

    packages="ca-certificates libc6 libgssapi-krb5-2 libstdc++6 tzdata zlib1g"

    case "${os_major_version}" in
        16)
            packages="${packages} libgcc1 libicu55 libssl1.0.0"
            ;;
        18)
            packages="${packages} libgcc1 libicu60 libssl1.1"
            ;;
        20)
            packages="${packages} libgcc-s1 libicu66 libssl1.1"
            ;;
        22)
            packages="${packages} libgcc-s1 libicu70 libssl3"
            ;;
        23)
            packages="${packages} libgcc-s1 libicu72 libssl3"
            ;;
        24)
            packages="${packages} libgcc-s1 libicu74 libssl3"
            ;;
        25)
            packages="${packages} libgcc-s1 libicu76 libssl3"
            ;;
        26)
            packages="${packages} libgcc-s1 libicu78 libssl3t64"
            ;;
        *)
            ;;
    esac

    sudo apt-get -y install $packages
fi