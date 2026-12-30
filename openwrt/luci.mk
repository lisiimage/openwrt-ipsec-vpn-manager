# SPDX-License-Identifier: MIT
include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-ikev2-manager
include ./version.mk
PKG_BUILD_DEPENDS:=luci-base/host

include $(INCLUDE_DIR)/package.mk

define Package/luci-app-ikev2-manager
  PKGARCH:=all
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=IPsec VPN Manager
  URL:=https://github.com/lisiimage/openwrt-ipsec-vpn-manager
  DEPENDS:=+ikev2-manager-core +firewall4 +luci-base +rpcd \
    +ucode +ucode-mod-fs +jsonfilter \
    +strongswan +strongswan-swanctl +xl2tpd +ppp-mod-pppol2tp \
    +kmod-ipsec +kmod-ppp +kmod-nft-xfrm +kmod-crypto-cbc +kmod-crypto-sha256 \
    +kmod-crypto-authenc +kmod-crypto-sha1 +kmod-crypto-hmac \
    +strongswan-mod-xauth-generic +strongswan-mod-attr +strongswan-mod-sha1 \
    +strongswan-mod-md5 +kmod-ipsec4 +kmod-crypto-gcm \
    +strongswan-charon +strongswan-mod-hmac +strongswan-mod-kdf \
    +strongswan-mod-sha2 +strongswan-mod-constraints +strongswan-mod-gcm \
    +strongswan-mod-aes +strongswan-mod-random +strongswan-mod-pkcs1 \
    +strongswan-mod-kernel-netlink +strongswan-mod-socket-default +strongswan-mod-x509 \
    +strongswan-mod-pem +strongswan-mod-openssl +strongswan-mod-pkcs8 \
    +strongswan-mod-revocation
  EXTRA_DEPENDS:=ikev2-manager-core (=$(PKG_VERSION)-r$(PKG_RELEASE))
endef

define Package/luci-app-ikev2-manager/description
  LuCI management of IKEv2 certificates, L2TP/IPsec and XAuth,
  with encrypted backups and firewall integration.
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
	$(CP) ./LICENSE $(PKG_BUILD_DIR)/
endef

define Build/Configure
endef
define Build/Compile
	po2lmo ./po/zh_Hans/ikev2-manager.po $(PKG_BUILD_DIR)/ikev2-manager.zh-cn.lmo
endef

define Package/luci-app-ikev2-manager/install
	$(CP) ./files/. $(1)/
	$(INSTALL_DIR) $(1)/usr/lib/lua/luci/i18n
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/ikev2-manager.zh-cn.lmo $(1)/usr/lib/lua/luci/i18n/
endef

define Package/luci-app-ikev2-manager/preinst
#!/bin/sh
[ -z "$${IPKG_INSTROOT}" ] && [ "$${IPKG_NO_SCRIPT}" != 1 ] || exit 0
mkdir -p /var/run/ike-manager-installing
endef

define Package/luci-app-ikev2-manager/postinst
#!/bin/sh
[ -z "$${IPKG_INSTROOT}" ] && [ "$${IPKG_NO_SCRIPT}" != 1 ] || exit 0
/usr/libexec/ike-manager/package install
endef

define Package/luci-app-ikev2-manager/prerm
#!/bin/sh
[ -z "$${IPKG_INSTROOT}" ] && [ "$${IPKG_NO_SCRIPT}" != 1 ] || exit 0
[ "$${PKG_UPGRADE}" != 1 ] || exit 0
/usr/libexec/ike-manager/package remove
endef

define Package/luci-app-ikev2-manager/postrm
#!/bin/sh
[ -z "$${IPKG_INSTROOT}" ] && [ "$${IPKG_NO_SCRIPT}" != 1 ] || exit 0
[ "$${PKG_UPGRADE}" != 1 ] || exit 0
rmdir /var/run/ike-manager-installing 2>/dev/null || :
rm -f /tmp/luci-indexcache*
[ ! -x /etc/init.d/rpcd ] || /etc/init.d/rpcd restart
endef

$(eval $(call BuildPackage,luci-app-ikev2-manager))
