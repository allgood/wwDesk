#!/usr/bin/env python3
"""
CI build helper — uses DVForge's Build class to compile wwDesk.
Called from GitHub Actions with the target platform as argument.

Usage:
  python3 ci_build.py windows [--version 1.5.1]
  python3 ci_build.py macos [--version 1.5.1]
  python3 ci_build.py android [--version 1.5.1] [--arch arm64|armv7|x86_64|universal]
"""
import argparse
import json
import os
import sys

def main():
    parser = argparse.ArgumentParser(description="wwDesk CI build")
    parser.add_argument("platform", choices=["windows", "macos", "android", "linux"])
    parser.add_argument("--version", default="1.5.1")
    parser.add_argument("--arch", default="", help="Android arch or macOS arch")
    parser.add_argument("--target", default="", help="Specific target ID (e.g. linux-x86_64-deb)")
    parser.add_argument("--config", default="config/wwdesk.json")
    parser.add_argument("--dvforge", default="DVForge")
    args = parser.parse_args()

    # Add DVForge to path
    dvforge_dir = os.path.abspath(args.dvforge)
    sys.path.insert(0, dvforge_dir)

    from builder import orchestrator, config_gen

    # Load config
    config_path = os.path.abspath(args.config)
    with open(config_path) as f:
        config = json.load(f)

    # Set version
    config["version"] = args.version

    # Determine target IDs
    target_map = {
        "windows": ["windows-x86_64-exe", "windows-x86_64-msi"],
        "macos": ["macos-arm64-dmg"],
        "android": {
            "arm64": ["android-arm64"],
            "armv7": ["android-armv7"],
            "x86_64": ["android-x86_64"],
            "universal": ["android-universal"],
            "": ["android-universal", "android-arm64", "android-armv7", "android-x86_64"],
        },
        "linux": {
            "x86_64": ["linux-x86_64-deb"],
            "aarch64": ["linux-aarch64-deb"],
            "": ["linux-x86_64-deb"],
        },
    }

    if args.platform == "android":
        arch = args.arch or "universal"
        target_ids = target_map["android"].get(arch, ["android-universal"])
    elif args.platform == "linux":
        if args.target:
            target_ids = [args.target]
        else:
            arch = args.arch or "x86_64"
            target_ids = target_map["linux"].get(arch, ["linux-x86_64-deb"])
    else:
        target_ids = target_map[args.platform]

    # Workspace
    workspace = os.path.abspath("workspace")
    os.makedirs(workspace, exist_ok=True)

    # Set up LLVM in DVForge's expected location (.toolchains/llvm)
    # This is required for _wire_llvm_ffigen_includes() to find stdbool.h
    llvm_path = os.environ.get("LIBCLANG_PATH", "")
    if llvm_path:
        # LIBCLANG_PATH points to the lib directory, go up to get LLVM home
        llvm_home = os.path.dirname(llvm_path)
        tc_llvm_dir = os.path.join(dvforge_dir, ".toolchains", "llvm")
        os.makedirs(os.path.dirname(tc_llvm_dir), exist_ok=True)
        if not os.path.exists(tc_llvm_dir):
            os.symlink(llvm_home, tc_llvm_dir)
            print(f"Linked LLVM: {llvm_home} -> {tc_llvm_dir}")

    # Copy icon to workspace/branding/ for DVForge
    branding_dir = os.path.join(dvforge_dir, "workspace", "branding")
    os.makedirs(branding_dir, exist_ok=True)

    # Resolve icon path from config (relative to repo root)
    repo_root = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(repo_root)  # scripts/ -> repo root
    icon_src = config.get("iconFile", "")
    if icon_src:
        icon_path = os.path.join(repo_root, icon_src) if not os.path.isabs(icon_src) else icon_src
        if os.path.isfile(icon_path):
            import shutil
            ext = os.path.splitext(icon_path)[1] or ".png"
            shutil.copy2(icon_path, os.path.join(branding_dir, f"icon{ext}"))
            config["iconFile"] = os.path.join(branding_dir, f"icon{ext}")
            config["logoFile"] = os.path.join(branding_dir, f"icon{ext}")
            print(f"  · Icon copied: {icon_path} -> {branding_dir}/icon{ext}")

    # Handle Android signing
    if args.platform == "android":
        keystore_b64 = os.environ.get("ANDROID_SIGNING_KEY_B64", "")
        if keystore_b64:
            import base64
            signing_dir = os.path.join(dvforge_dir, "workspace", "signing")
            os.makedirs(signing_dir, exist_ok=True)
            ks_path = os.path.join(signing_dir, "wwdesk.jks")
            with open(ks_path, "wb") as f:
                f.write(base64.b64decode(keystore_b64))
            config["signAndroidKeystore"] = ks_path
            config["signAndroidAlias"] = os.environ.get("ANDROID_ALIAS", "wwdesk")
            config["signAndroidStorePassword"] = os.environ.get("ANDROID_KEY_STORE_PASSWORD", "")
            config["signAndroidKeyPassword"] = os.environ.get("ANDROID_KEY_PASSWORD", "")

    # Patch source after DVForge checkout to avoid conflicts with original rustdesk
    original_checkout = orchestrator.Build.checkout_source
    def patched_checkout(self):
        original_checkout(self)
        # Patch LAN broadcast port to avoid conflict with rustdesk
        # Original: RENDEZVOUS_PORT + 3 = 21119
        # wwDesk:   RENDEZVOUS_PORT + 5 = 21121 (avoids conflict)
        lan_file = os.path.join(self.src_dir, "src", "lan.rs")
        if os.path.isfile(lan_file):
            with open(lan_file, "r") as f:
                content = f.read()
            content = content.replace(
                "(RENDEZVOUS_PORT + 3) as _",
                "(RENDEZVOUS_PORT + 5) as _"
            )
            with open(lan_file, "w") as f:
                f.write(content)
            print("  · Patched LAN broadcast port to 21121 (RENDEZVOUS_PORT + 5)")
        # Linux-only: patch D-Bus name
        if self.host.get("os") == "Linux":
            dbus_file = os.path.join(self.src_dir, "src", "server", "dbus.rs")
            if os.path.isfile(dbus_file):
                with open(dbus_file, "r") as f:
                    content = f.read()
                content = content.replace(
                    'const DBUS_NAME: &str = "org.rustdesk.rustdesk"',
                    'const DBUS_NAME: &str = "org.wwdesk.wwdesk"'
                )
                with open(dbus_file, "w") as f:
                    f.write(content)
                print("  · Patched D-Bus name to org.wwdesk.wwdesk")
    orchestrator.Build.checkout_source = patched_checkout

    # Create build
    build = orchestrator.Build(
        version=args.version,
        target_ids=target_ids,
        config=config,
        workspace=workspace,
        log=lambda msg: print(msg, flush=True),
    )

    # Execute
    result = build.execute()

    if not result.get("ok"):
        print(f"\nBUILD FAILED: {result.get('error', 'unknown error')}", file=sys.stderr)
        sys.exit(1)

    # Post-process: fix .deb package name to avoid conflict with original rustdesk
    if args.platform == "linux":
        import glob
        import subprocess
        import tempfile
        deb_files = glob.glob(os.path.join(workspace, "**/*.deb"), recursive=True)
        for deb_path in deb_files:
            print(f"\nRenaming .deb package from 'rustdesk' to 'wwdesk': {deb_path}")
            with tempfile.TemporaryDirectory() as tmpdir:
                # Extract control (goes to DEBIAN/ inside tmpdir)
                subprocess.run(["dpkg-deb", "-e", deb_path, os.path.join(tmpdir, "DEBIAN")], check=True)
                # Extract data directly to tmpdir (not to a subdirectory)
                subprocess.run(["dpkg-deb", "-x", deb_path, tmpdir], check=True)
                # Fix control file
                control_path = os.path.join(tmpdir, "DEBIAN", "control")
                with open(control_path, "r") as f:
                    lines = f.readlines()
                # Rewrite control file with package name changed
                new_lines = []
                for line in lines:
                    if line.startswith("Package:"):
                        new_lines.append("Package: wwdesk\n")
                    elif line.startswith("Provides:"):
                        new_lines.append(line.rstrip() + ", wwdesk-remote-desktop\n")
                    else:
                        new_lines.append(line)
                if not any("Provides:" in l for l in new_lines):
                    for i, line in enumerate(new_lines):
                        if line.strip() == "":
                            new_lines.insert(i, "Provides: wwdesk-remote-desktop\n")
                            break
                    else:
                        new_lines.append("Provides: wwdesk-remote-desktop\n")
                with open(control_path, "w") as f:
                    f.writelines(new_lines)
                # Rename /usr/share/rustdesk/ to /usr/share/wwdesk/ to avoid ALL file conflicts
                share_old = os.path.join(tmpdir, "usr", "share", "rustdesk")
                share_new = os.path.join(tmpdir, "usr", "share", "wwdesk")
                if os.path.isdir(share_old):
                    os.rename(share_old, share_new)
                    print(f"  ✓ Renamed /usr/share/rustdesk/ -> /usr/share/wwdesk/")
                    # Patch all references in postinst/prerm
                    for script_name in ("postinst", "prerm", "postrm", "preinst"):
                        script_path = os.path.join(tmpdir, "DEBIAN", script_name)
                        if os.path.exists(script_path):
                            with open(script_path, "r") as f:
                                content = f.read()
                            content = content.replace("/usr/share/rustdesk", "/usr/share/wwdesk")
                            with open(script_path, "w") as f:
                                f.write(content)
                # Rename service file
                service_old = os.path.join(tmpdir, "usr", "share", "wwdesk", "files", "systemd", "rustdesk.service")
                service_new = os.path.join(tmpdir, "usr", "share", "wwdesk", "files", "systemd", "wwdesk.service")
                if os.path.exists(service_old):
                    os.rename(service_old, service_new)
                    with open(service_new, "r") as f:
                        svc_content = f.read()
                    svc_content = svc_content.replace("rustdesk", "wwdesk")
                    with open(service_new, "w") as f:
                        f.write(svc_content)
                    print(f"  ✓ Renamed and patched service file to wwdesk.service")
                # Rename .desktop files to avoid conflict with rustdesk package
                apps_dir = os.path.join(tmpdir, "usr", "share", "applications")
                if os.path.isdir(apps_dir):
                    for fname in os.listdir(apps_dir):
                        if "rustdesk" in fname:
                            old_path = os.path.join(apps_dir, fname)
                            new_name = fname.replace("rustdesk", "wwdesk")
                            new_path = os.path.join(apps_dir, new_name)
                            os.rename(old_path, new_path)
                            # Patch contents
                            with open(new_path, "r") as f:
                                content = f.read()
                            content = content.replace("Name=RustDesk", "Name=wwDesk")
                            content = content.replace("Icon=rustdesk", "Icon=wwdesk")
                            content = content.replace("Exec=rustdesk", "Exec=wwdesk")
                            content = content.replace("TryExec=rustdesk", "TryExec=wwdesk")
                            content = content.replace("StartupWMClass=rustdesk", "StartupWMClass=wwdesk")
                            with open(new_path, "w") as f:
                                f.write(content)
                            print(f"  ✓ Renamed and patched {fname} -> {new_name}")
                # Rename icon files from rustdesk to wwdesk
                icons_dir = os.path.join(tmpdir, "usr", "share", "icons", "hicolor")
                if os.path.isdir(icons_dir):
                    for root, dirs, files in os.walk(icons_dir):
                        for fname in files:
                            old_path = os.path.join(root, fname)
                            # Replace any icon file with our WW icon
                            if fname.endswith((".png", ".svg")) and ("rustdesk" in fname or "wwdesk" in fname):
                                # Copy our icon over it
                                import shutil as sh
                                sh.copy2(os.path.join(repo_root, "assets", "icon.png"), old_path)
                                print(f"  ✓ Replaced icon {fname}")
                            # Also rename rustdesk -> wwdesk if needed
                            if "rustdesk" in fname:
                                new_name = fname.replace("rustdesk", "wwdesk")
                                new_path = os.path.join(root, new_name)
                                if not os.path.exists(new_path):
                                    os.rename(old_path, new_path)
                                    print(f"  ✓ Renamed icon {fname} -> {new_name}")
                # Patch polkit actions
                polkit_dir = os.path.join(tmpdir, "usr", "share", "polkit-1", "actions")
                if os.path.isdir(polkit_dir):
                    for fname in os.listdir(polkit_dir):
                        if "rustdesk" in fname:
                            old_path = os.path.join(polkit_dir, fname)
                            new_name = fname.replace("rustdesk", "wwdesk")
                            new_path = os.path.join(polkit_dir, new_name)
                            os.rename(old_path, new_path)
                            with open(new_path, "r") as f:
                                content = f.read()
                            content = content.replace("rustdesk", "wwdesk")
                            content = content.replace("RustDesk", "wwDesk")
                            with open(new_path, "w") as f:
                                f.write(content)
                            print(f"  ✓ Renamed and patched polkit {fname} -> {new_name}")
                # Patch postinst to use wwdesk service
                postinst = os.path.join(tmpdir, "DEBIAN", "postinst")
                if os.path.exists(postinst):
                    with open(postinst, "r") as f:
                        content = f.read()
                    content = content.replace("rustdesk.service", "wwdesk.service")
                    content = content.replace("enable rustdesk", "enable wwdesk")
                    content = content.replace("start rustdesk", "start wwdesk")
                    content = content.replace("stop rustdesk", "stop wwdesk")
                    content = content.replace("disable rustdesk", "disable wwdesk")
                    # Remove the /usr/bin/rustdesk symlink — it conflicts with original rustdesk
                    content = content.replace(
                        '\tln -f -s /usr/share/wwdesk/wwdesk /usr/bin/rustdesk\n',
                        ''
                    )
                    with open(postinst, "w") as f:
                        f.write(content)
                    print(f"  ✓ Patched postinst for wwdesk service")
                # Patch prerm to use wwdesk service
                prerm = os.path.join(tmpdir, "DEBIAN", "prerm")
                if os.path.exists(prerm):
                    with open(prerm, "r") as f:
                        content = f.read()
                    content = content.replace("rustdesk.service", "wwdesk.service")
                    content = content.replace("stop rustdesk", "stop wwdesk")
                    content = content.replace("disable rustdesk", "disable wwdesk")
                    # Remove the /usr/bin/rustdesk removal line
                    content = content.replace(
                        '\t\trm -f /usr/bin/rustdesk\n',
                        ''
                    )
                    with open(prerm, "w") as f:
                        f.write(content)
                    print(f"  ✓ Patched prerm for wwdesk service")
                # Repack
                subprocess.run(["dpkg-deb", "--build", "-Zxz", tmpdir, deb_path], check=True)
            print(f"  ✓ Repacked as 'wwdesk'")

    print(f"\nBuild succeeded in {result['seconds']}s")
    print(f"Artifacts: {result['artifacts']}")

    # Write artifact paths for upload
    with open("build_artifacts.json", "w") as f:
        json.dump(result["artifacts"], f)

if __name__ == "__main__":
    main()
