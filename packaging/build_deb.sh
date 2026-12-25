#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PKG_NAME="apphub"
VERSION="1.0.0"
ARCH="all"
BUILD_DIR="${ROOT_DIR}/build/${PKG_NAME}_${VERSION}_${ARCH}"
OUT_DEB="${ROOT_DIR}/dist/${PKG_NAME}_${VERSION}_${ARCH}.deb"

echo "Building ${OUT_DEB}..."

rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}/DEBIAN"
mkdir -p "${BUILD_DIR}/usr/lib/${PKG_NAME}"
mkdir -p "${BUILD_DIR}/usr/bin"
mkdir -p "${BUILD_DIR}/usr/share/applications"
mkdir -p "${BUILD_DIR}/usr/share/icons/hicolor/scalable/apps"
mkdir -p "${ROOT_DIR}/dist"

# Copy application source
cp "${ROOT_DIR}/main.py" "${BUILD_DIR}/usr/lib/${PKG_NAME}/"
cp -r "${ROOT_DIR}/core" "${BUILD_DIR}/usr/lib/${PKG_NAME}/"
cp -r "${ROOT_DIR}/ui" "${BUILD_DIR}/usr/lib/${PKG_NAME}/"
cp -r "${ROOT_DIR}/assets" "${BUILD_DIR}/usr/lib/${PKG_NAME}/"
cp -r "${ROOT_DIR}/data" "${BUILD_DIR}/usr/lib/${PKG_NAME}/"

# Remove __pycache__ from staged package
find "${BUILD_DIR}" -type d -name "__pycache__" -exec rm -rf {} +

# Create launcher wrapper
cat << 'EOF' > "${BUILD_DIR}/usr/bin/apphub"
#!/usr/bin/env bash
exec python3 /usr/lib/apphub/main.py "$@"
EOF
chmod 0755 "${BUILD_DIR}/usr/bin/apphub"

# Desktop entry and icon
cp "${ROOT_DIR}/packaging/apphub.desktop" "${BUILD_DIR}/usr/share/applications/apphub.desktop"
cp "${ROOT_DIR}/assets/icons/apphub.svg" "${BUILD_DIR}/usr/share/icons/hicolor/scalable/apps/apphub.svg"

# Debian control metadata
cp "${ROOT_DIR}/packaging/debian/control" "${BUILD_DIR}/DEBIAN/control"
chmod 0755 "${BUILD_DIR}/DEBIAN"
chmod 0644 "${BUILD_DIR}/DEBIAN/control"

dpkg-deb --build --root-owner-group "${BUILD_DIR}" "${OUT_DEB}"
echo "Successfully built: ${OUT_DEB}"
