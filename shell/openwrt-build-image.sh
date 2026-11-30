#!/bin/bash

env

if [ "$setup" = true ];then
  sed -i -e '/^wget.*sha256sums.asc/d' -e '/^gpg.*/d' -e '/^sha256sum -c.*/d' setup.sh && ./setup.sh
fi

id;pwd;ls -al

(
export PATH=$(pwd)/staging_dir/host/bin:$PATH

package_dir=$(echo "$VERSION_PATH" | awk -F'[/.]' '$1=="releases" {print "releases/""packages-"$2"."$3; next} {print "snapshots/""packages"}')

arch_packages=$(TOPDIR="$PWD" make --no-print-directory -C target/linux/ val.ARCH_PACKAGES)

openwrt_plugin="https://openwrt-download.czy21.com/$package_dir/$arch_packages/plugin"

if grep -q '^CONFIG_USE_APK=y' .config;then
  openwrt_plugin="${openwrt_plugin}/packages.adb"

  [ -f "repositories.bak" ] || cp -rv repositories repositories.bak
  cp -rv repositories.bak repositories

  sed -i -e "1i ${openwrt_plugin}" -e "s|https://downloads.openwrt.org|${mirror}|" repositories
  cat repositories

  cp -rv /data/apk.pub keys/

  mkdir -p files/etc/apk/keys
  cp -rv /data/apk.pub files/etc/apk/keys/openwrt-plugin.pem

  mkdir -p files/etc/uci-defaults/
  tee files/etc/uci-defaults/99-setup << EOF
#!/bin/sh
echo "Appending customfeeds..."
echo "${openwrt_plugin}" > /etc/apk/repositories.d/customfeeds.list
sed -i -e 's|.*disabled.*||' /etc/config/wireless || true
EOF
else
  openwrt_plugin="src/gz openwrt_plugin ${openwrt_plugin}"

  [ -f "repositories.conf.bak" ] || cp -rv repositories.conf repositories.conf.bak
  cp -rv repositories.conf.bak repositories.conf

  sed -i -e "\$a ${openwrt_plugin}" -e "s|https://downloads.openwrt.org|${mirror}|" repositories.conf
  cat repositories.conf

  ln -snf /data/pri.key key-build
  ln -snf /data/pub.key key-build.pub

  OPKG_KEYS=keys ./scripts/opkg-key add /data/pub.key
  OPKG_KEYS=files/etc/opkg/keys ./scripts/opkg-key add /data/pub.key

  mkdir -p files/etc/uci-defaults/
  tee files/etc/uci-defaults/99-setup << EOF
#!/bin/sh
echo "Appending customfeeds..."
echo "${openwrt_plugin}" > /etc/opkg/customfeeds.conf
if [ -f "/etc/config/wireless" ];then
  sed -i -e 's|.*disabled.*||' /etc/config/wireless
fi
EOF
fi
)
make image PROFILE=nokia_xg-040g-md PACKAGES="-dnsmasq kmod-tcp-bbr kmod-nft-tproxy kmod-nft-socket kmod-ipt-ipset dnsmasq-full softethervpn5-server openssh-client luci luci-compat luci-proto-wireguard qrencode luci-app-uhttpd luci-app-nlbwmon luci-app-wol luci-app-vlmcsd luci-app-acme acme-acmesh-dnsapi luci-app-ddns ddns-scripts ddns-scripts-aliyun ddns-scripts-cloudflare luci-app-watchcat luci-app-ttyd luci-app-commands" FILES=files
# make image PROFILE=generic FILES=files
# make image PROFILE=generic PACKAGES="coreutils-rm coreutils-cp coreutils-mv -dnsmasq bash kmod-tcp-bbr kmod-nf-tproxy kmod-nf-socket kmod-ipt-ipset dnsmasq-full netdata iperf3 softethervpn5-server openssh-client ipmitool luci luci-compat luci-proto-wireguard luci-proto-openconnect luci-proto-gre luci-proto-vxlan qrencode luci-app-uhttpd luci-app-attendedsysupgrade luci-app-nlbwmon luci-app-snmpd luci-app-qos luci-app-sqm luci-app-upnp luci-app-wol luci-app-vlmcsd luci-app-adguardhome luci-app-dnsproxy luci-app-smartdns luci-app-openvpn openvpn-openssl openvpn-easy-rsa openvpn-auth freeradius3-utils luci-app-ocserv luci-app-acme acme-acmesh-dnsapi luci-app-ddns ddns-scripts ddns-scripts-aliyun ddns-scripts-cloudflare luci-app-omcproxy luci-app-udpxy luci-app-watchcat luci-app-ttyd luci-app-commands luci-app-frpc luci-app-frps luci-app-nut luci-app-sshtunnel fdisk cfdisk blockd gcc sudo shadow-su sed vim python3 python3-bcrypt python3-venv rsync msmtp luci-app-aria2 ariang luci-app-ksmbd luci-app-nfs aliyun-cli kmod-macvlan dockerd docker-compose luci-app-dockerman" ROOTFS_PARTSIZE=1024 CONFIG_VMDK_IMAGES=y CONFIG_ISO_IMAGES=y FILES=files