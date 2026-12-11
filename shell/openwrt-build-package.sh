#!/bin/bash

env

FEEDNAME=ci

ls -al /ci

if [ "$setup" = true ];then
  sed -i -e '/^wget.*sha256sums.asc/d' -e '/^gpg.*/d' -e '/^sha256sum -c.*/d' setup.sh && ./setup.sh
fi

sed -e "s|https://git.openwrt.org/\(.*\)/|$origin/openwrt/|g" \
    -e "s|https://github.com/openwrt/|$origin/openwrt/|g" feeds.conf.default > feeds.conf

echo "src-link $FEEDNAME /ci/" >> feeds.conf

EXTRA_FEEDS=""

ALL_CUSTOM_FEEDS="$FEEDNAME "
#shellcheck disable=SC2153
for EXTRA_FEED in $EXTRA_FEEDS; do
	echo "$EXTRA_FEED" | tr '|' ' ' >> feeds.conf
	ALL_CUSTOM_FEEDS+="$(echo "$EXTRA_FEED" | cut -d'|' -f2) "
done

./scripts/feeds update -a
for FEED in $ALL_CUSTOM_FEEDS; do
	./scripts/feeds install -p "$FEED" -f -a
done

cat > .config <<'EOF'
EOF
make defconfig
./scripts/diffconfig.sh

rm -rf dl && ln -snf /data/sources dl

make -j $(nproc) $2 V=s
for FEED in $ALL_CUSTOM_FEEDS; do
	find bin/packages/*/"$FEED" -type d -name '*.dir' -exec rm -rf {} +
	find bin/packages/*/"$FEED" -type f -name '*.apk' -print0 | sort -z | while IFS= read -r -d '' t;do
	  t_dir="${t%.*}.dir"
	  mkdir -p $t_dir
	  ./staging_dir/host/bin/apk --allow-untrusted extract --destination $t_dir $t
	  ./staging_dir/host/bin/apk --allow-untrusted adbdump --format json $t > $t_dir/meta.json
	done
done