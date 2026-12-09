#!/bin/bash

set -x
setup=${setup:-'false'}
mirror=${mirror:-'https://openwrt-dlc.czy21.com/openwrt'}
origin=${origin:-'https://gitea.czy21.com:8443'}
branch=${branch:-'main'}
target=${1:-'x86/64'}
source=/mnt/c/Users/bruce/Desktop/dev/gitea-project/czy21/openwrt-plugin
plugin=$HOME/openwrt-tmp
output=/mnt/c/Users/bruce/Desktop/dev/gitea-project/czy21/openwrt-output
set +x

mkdir -p ${output} ${plugin}

cp -r $source/* ${plugin}
chmod -R 777 ${plugin}

find $plugin -name 'Makefile' -type f -print0 | while IFS= read -r -d '' t;do
  sed -i \
    -e "s|include ../../luci.mk|include $\(TOPDIR\)/feeds/luci/luci.mk|g" \
    -e "s|include ../../packages/|include $\(TOPDIR\)/feeds/packages/|g" \
    -e "s|include ../../lang/|include $\(TOPDIR\)/feeds/packages/lang/|g" \
    $t
done