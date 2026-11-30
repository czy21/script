#!/bin/bash

cd $(cd "$(dirname "$0")"; pwd)
source ./openwrt-build-config.sh
container_name=openwrt-ib-$(echo $target | sed 's|/|-|')-${branch}-dev
status=$(docker inspect --format='{{.State.Running}}' ${container_name} 2>/dev/null)

sudo mkdir -p ${volume}/${container_name}
sudo chown 1000:1000 ${volume}/${container_name}

if [ -z "$status" ];then
  docker run --detach -it --name ${container_name} \
    -v ${volume}/${container_name}:/builder \
    -v openwrt-archive:/data \
    -v $source:/ci openwrt/imagebuilder:x86-64-$branch
fi

if [ "$status" = "false" ];then
  docker start ${container_name}
fi

docker exec \
  -e setup=$setup -e mirror=$mirror -e origin=$origin -e branch=$branch \
  -e UPSTREAM_URL=$mirror -e VERSION_PATH=$VERSION_PATH -e TARGET=$target \
  -i ${container_name} bash -s -- "$@" < ./$(basename $0 | sed 's|-exec||')