#!/usr/bin/env bash
# Generate Android signing keystore for wwDesk
# Run once, then upload the .jks file as a GitHub secret.
set -euo pipefail

ALIAS="wwdesk"
STORE_PASS="WwDesk2024!"
KEY_PASS="WwDesk2024!"
VALIDITY=10000
KEYSTORE="wwdesk.jks"

echo "Generating Android signing keystore..."

keytool -genkeypair \
  -v \
  -keystore "$KEYSTORE" \
  -alias "$ALIAS" \
  -keyalg RSA \
  -keysize 2048 \
  -validity "$VALIDITY" \
  -storepass "$STORE_PASS" \
  -keypass "$KEY_PASS" \
  -dname "CN=WwDesk, OU=WW Informatica, O=WW, L=Brasil, S=SP, C=BR"

echo ""
echo "Keystore created: $KEYSTORE"
echo ""
echo "To upload as GitHub secret (base64-encoded):"
echo "  base64 -w0 $KEYSTORE | gh secret set ANDROID_SIGNING_KEY"
echo ""
echo "Also set these secrets:"
echo "  gh secret set ANDROID_ALIAS          --body '$ALIAS'"
echo "  gh secret set ANDROID_KEY_STORE_PASSWORD --body '$STORE_PASS'"
echo "  gh secret set ANDROID_KEY_PASSWORD    --body '$KEY_PASS'"
