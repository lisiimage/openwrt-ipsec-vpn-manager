# SPDX-License-Identifier: MIT
# Add LinkEase desktop registration only in App Hub exports.
/^define Package\/luci-app-ikev2-manager\// { hook = $2 }
/^#!\/bin\/sh$/ && hook ~ /\/postinst$/ {
    print
    print "if [ \"$${IPKG_NO_SCRIPT}\" != 1 ]; then"
    print "  dir=\"$${IPKG_INSTROOT}/usr/share/linkeasefull/desktop-apps.d\""
    print "  link=\"$$dir/30-ikev2-manager.json\""
    print "  if [ ! -e \"$$link\" ] && [ ! -L \"$$link\" ]; then"
    print "    mkdir -p \"$$dir\" && ln -s /usr/share/ikev2-manager/ikev2-manager-plugin.json \"$$link\" || exit 1"
    print "  fi"
    print "fi"
    next
}
/^\[ -z / && hook ~ /\/prerm$/ {
    print "[ \"$${IPKG_NO_SCRIPT}\" != 1 ] || exit 0"
    next
}
/^\/usr\/libexec\/ike-manager\/package remove$/ && hook ~ /\/prerm$/ {
    print "if [ -z \"$${IPKG_INSTROOT}\" ]; then " $0 " || exit 1; fi"
    print "link=\"$${IPKG_INSTROOT}/usr/share/linkeasefull/desktop-apps.d/30-ikev2-manager.json\""
    print "if [ \"$$(readlink \"$$link\")\" = /usr/share/ikev2-manager/ikev2-manager-plugin.json ]; then"
    print "  rm -f \"$$link\""
    print "fi"
    next
}
{ print }
